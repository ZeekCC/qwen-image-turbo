# -*- coding: utf-8 -*-
"""昇腾 NPU 兼容补丁。

已知问题：Qwen-Image-2.1 的旋转位置编码（QwenImage21Rope）把频率存成 complex64，
并在 forward 里用 `self.freqs[i][index]` 做索引。昇腾的 aclnnIndex 不支持 complex64：
  Tensor self not implemented for DT_COMPLEX64

做法：把这段 RoPE 计算整体放到 CPU 上执行（张量很小，16k token × 64 维只有几 MB），
算完再搬回原设备。这样既避开复数索引，也避开索引张量建在 NPU 上导致的 device 不匹配。
"""

import inspect

import torch


def _freqs_to_cpu(freqs):
    if isinstance(freqs, (tuple, list)):
        return type(freqs)(f.cpu() if torch.is_tensor(f) else f for f in freqs)
    if torch.is_tensor(freqs):
        return freqs.cpu()
    return freqs


def patch_complex_pos_embed(pipe, verbose=True):
    transformer = getattr(pipe, "transformer", None)
    pos_embed = getattr(transformer, "pos_embed", None) if transformer is not None else None
    if pos_embed is None:
        return False
    if getattr(pos_embed, "_npu_complex_index_patch", False):
        return True

    original_forward = pos_embed.forward
    params = list(inspect.signature(original_forward).parameters)
    dev_pos = params.index("device") if "device" in params else None

    def forward(*args, **kwargs):
        # 记下调用方要求的设备，内部一律用 CPU
        real_device = kwargs.get("device")
        if real_device is None and dev_pos is not None and len(args) > dev_pos:
            real_device = args[dev_pos]

        args = list(args)
        if dev_pos is not None:
            if len(args) > dev_pos:
                args[dev_pos] = torch.device("cpu")
            else:
                kwargs["device"] = torch.device("cpu")
        args = tuple(a.cpu() if torch.is_tensor(a) else a for a in args)

        saved = pos_embed.freqs
        pos_embed.freqs = _freqs_to_cpu(saved)
        try:
            out = original_forward(*args, **kwargs)
        finally:
            pos_embed.freqs = saved

        if real_device is not None and torch.is_tensor(out):
            out = out.to(real_device)
        return out

    pos_embed.forward = forward
    pos_embed._npu_complex_index_patch = True
    if verbose:
        print("[patch] RoPE 的复数索引改在 CPU 上算，算完搬回设备")
    return True


def apply_npu_patches(pipe):
    patch_complex_pos_embed(pipe)
