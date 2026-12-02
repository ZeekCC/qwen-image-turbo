# -*- coding: utf-8 -*-
"""昇腾 NPU 兼容补丁。

已知问题：Qwen-Image-2.1 的旋转位置编码把频率存成 complex64，并在 forward 里用
`self.freqs[i][index]` 做索引。昇腾的 aclnnIndex 不支持 complex64，报
  Tensor self not implemented for DT_COMPLEX64
所以把这一步的索引搬到 CPU 执行，算完再搬回设备。复数乘法本身仍在 NPU 上做，
如果后续报复数算子不支持，再在这里改成 cos/sin 实数实现。
"""

import torch


def _move_freqs_to_cpu(freqs):
    if isinstance(freqs, (tuple, list)):
        return type(freqs)(f.cpu() for f in freqs)
    if torch.is_tensor(freqs):
        return freqs.cpu()
    return freqs


def _move_freqs_back(freqs):
    return freqs


def patch_complex_pos_embed(pipe, verbose=True):
    """把 transformer.pos_embed.forward 包一层：复数缓冲和索引参数临时放 CPU。"""
    transformer = getattr(pipe, "transformer", None)
    pos_embed = getattr(transformer, "pos_embed", None) if transformer is not None else None
    if pos_embed is None:
        return False
    if getattr(pos_embed, "_npu_complex_index_patch", False):
        return True

    original_forward = pos_embed.forward

    def forward(*args, **kwargs):
        device = kwargs.pop("device", None)
        saved = pos_embed.freqs
        pos_embed.freqs = _move_freqs_to_cpu(saved)
        cpu_args = tuple(a.cpu() if torch.is_tensor(a) else a for a in args)
        try:
            out = original_forward(*cpu_args, **kwargs)
        finally:
            pos_embed.freqs = _move_freqs_back(saved)
        if device is not None and torch.is_tensor(out):
            out = out.to(device)
        return out

    pos_embed.forward = forward
    pos_embed._npu_complex_index_patch = True
    if verbose:
        print("[patch] 复数位置编码的索引改到 CPU 执行（NPU 的 aclnnIndex 不支持 complex64）")
    return True


def apply_npu_patches(pipe):
    patch_complex_pos_embed(pipe)
