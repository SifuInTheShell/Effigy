"""engine/trellis2/patches.py on the CPU: the vendored TRELLIS.2 imports, sparse attention runs on our SDPA
stand-in (no xformers / flash-attn), DINOv3 works on transformers 5, RMBG-2.0 is never built."""

import pytest

torch = pytest.importorskip("torch")
pytest.importorskip("transformers")
from engine.trellis2.patches import (
    BlockDiagonalMask,
    memory_efficient_attention,
    prepare,
)

trellis2 = prepare("/tmp")


def reference(q, k, v, lq, lkv):
    """Packed sequences attend only within themselves: one dense SDPA per sequence."""
    out, a, b = [], 0, 0
    for nq, nk in zip(lq, lkv):
        qi, ki, vi = (
            t[None].transpose(1, 2) for t in (q[a : a + nq], k[b : b + nk], v[b : b + nk])
        )
        out.append(torch.nn.functional.scaled_dot_product_attention(qi, ki, vi)[0].transpose(0, 1))
        a, b = a + nq, b + nk
    return torch.cat(out)


def test_varlen_attention_matches_per_sequence_reference():
    torch.manual_seed(0)
    lq, lkv = [5, 7, 5, 1, 7], [3, 8, 3, 2, 8]  # repeated shapes take the batched path
    q, k, v = torch.randn(sum(lq), 4, 16), torch.randn(sum(lkv), 4, 16), torch.randn(sum(lkv), 4, 8)
    got = memory_efficient_attention(
        q[None], k[None], v[None], BlockDiagonalMask.from_seqlens(lq, lkv)
    )[0]
    torch.testing.assert_close(got, reference(q, k, v, lq, lkv))


def test_vendored_sparse_attention_runs_on_the_shim():
    from trellis2.modules.sparse import VarLenTensor, config
    from trellis2.modules.sparse.attention.full_attn import sparse_scaled_dot_product_attention

    assert config.ATTN == "xformers"
    torch.manual_seed(1)
    seq = [6, 9]
    qkv = torch.randn(sum(seq), 3, 2, 8)
    out = sparse_scaled_dot_product_attention(
        VarLenTensor(qkv, VarLenTensor.layout_from_seqlen(seq))
    )
    q, k, v = qkv.unbind(1)
    torch.testing.assert_close(out.feats, reference(q, k, v, seq, seq))


def test_vendored_windowed_attention_runs_on_the_shim():
    from trellis2.modules.sparse import SparseTensor
    from trellis2.modules.sparse.attention.windowed_attn import (
        sparse_windowed_scaled_dot_product_self_attention,
    )

    torch.manual_seed(2)
    xyz = torch.unique(torch.randint(0, 16, (300, 3)), dim=0)
    coords = torch.cat([torch.zeros(len(xyz), 1, dtype=torch.int32), xyz.int()], 1)
    qkv = torch.randn(len(xyz), 3, 2, 8)
    out = sparse_windowed_scaled_dot_product_self_attention(SparseTensor(qkv, coords), 8).feats
    window = (xyz // 8 * torch.tensor([4, 2, 1])).sum(1)  # 2×2×2 windows of 8³
    want = torch.empty_like(out)
    for w in window.unique():
        idx = (window == w).nonzero()[:, 0]
        q, k, v = qkv[idx].unbind(1)
        want[idx] = reference(q, k, v, [len(idx)], [len(idx)])
    torch.testing.assert_close(out, want)


def test_dinov3_features_on_transformers_5():
    from transformers import DINOv3ViTConfig, DINOv3ViTModel
    from trellis2.modules.image_feature_extractor import DinoV3FeatureExtractor

    cfg = DINOv3ViTConfig(
        hidden_size=32,
        intermediate_size=64,
        num_hidden_layers=2,
        num_attention_heads=2,
        patch_size=16,
    )
    ext = DinoV3FeatureExtractor.__new__(DinoV3FeatureExtractor)  # skip the hub download
    ext.model = DINOv3ViTModel(cfg).eval()
    assert not hasattr(
        ext.model, "layer"
    )  # why upstream's extract_features breaks on transformers 5
    img = torch.randn(1, 3, 64, 64)
    with torch.no_grad():
        feats = ext.extract_features(img)
        hidden = ext.model.embeddings(img, bool_masked_pos=None)
        rope = ext.model.rope_embeddings(img)
        for block in ext.model.model.layer:
            hidden = block(hidden, position_embeddings=rope)
    torch.testing.assert_close(feats, torch.nn.functional.layer_norm(hidden, hidden.shape[-1:]))
    assert feats.shape[-1] == 32


def test_rmbg_is_never_built():
    from trellis2.pipelines import rembg

    stub = rembg.BiRefNet(model_name="briaai/RMBG-2.0")
    assert stub.to("cuda") is stub
    with pytest.raises(RuntimeError, match="steps.prep"):
        stub(None)


def test_no_random_init():
    from engine.trellis2.patches import no_random_init

    kaiming = torch.nn.init.kaiming_uniform_
    w = torch.full((4, 4), 7.0)
    with no_random_init():
        assert torch.nn.init.kaiming_uniform_(w) is w and (w == 7).all()
        torch.nn.Linear(4, 4)  # its reset_parameters goes through the no-ops
    assert torch.nn.init.kaiming_uniform_ is kaiming
    assert trellis2.models.from_pretrained.effigy_patched


def test_single_sequence_mask_matches_the_reference():
    torch.manual_seed(1)
    q, k, v = torch.randn(9, 4, 16), torch.randn(5, 4, 16), torch.randn(5, 4, 8)
    mask = BlockDiagonalMask.from_seqlens([9], [5])  # the direct SDPA path
    got = memory_efficient_attention(q[None], k[None], v[None], mask)[0]
    torch.testing.assert_close(got, reference(q, k, v, [9], [5]))


def test_lazy_flow_models_stream_weights_onto_the_gpu_and_drop_them(tmp_path):
    if not torch.cuda.is_available():
        pytest.skip("builds on the GPU")
    import json
    import types

    from safetensors.torch import save_file

    from engine.trellis2.patches import lazy_flow_models

    class TinyFlowModel(torch.nn.Module):
        def __init__(self, width):
            super().__init__()
            self.width, self.lin = width, torch.nn.Linear(width, width)
            self.register_buffer("rope_phases", torch.arange(width, dtype=torch.float32))

    src = TinyFlowModel(4)
    sd = {k: v.to(torch.float32) for k, v in src.state_dict().items() if k != "rope_phases"}
    save_file(sd, str(tmp_path / "m.safetensors"))
    (tmp_path / "m.json").write_text(json.dumps({"name": "TinyFlowModel", "args": {"width": 4}}))
    mod = types.SimpleNamespace(TinyFlowModel=TinyFlowModel, from_pretrained=lambda p: 1 / 0)
    lazy_flow_models(mod)

    m = mod.from_pretrained(str(tmp_path / "m"))
    assert m.width == 4 and m.lin.weight.is_meta  # attributes there, no weights held
    m.to(torch.device("cuda"))
    torch.testing.assert_close(m.lin.weight.cpu(), sd["lin.weight"])
    torch.testing.assert_close(m.rope_phases.cpu(), torch.arange(4.0))  # not in the checkpoint
    m.cpu()
    assert m.lin.weight.is_meta and m.rope_phases.is_meta


def test_low_vram_decoder_matches_upstream(monkeypatch):
    """19: tiny decoders built like the checkpoints (ConvNeXt blocks, channel-to-space upsampling): the shape
    decoder (predicts its subdivision) and the texture decoder (given it) decode the same with the low-VRAM
    blocks as upstream, a block of 1 row to all rows at a time. The convs are a pointwise stand-in: FlexGEMM needs
    a GPU, and 19 never touches the convs."""
    from trellis2.models.sc_vaes import sparse_unet_vae as vae
    from trellis2.modules import sparse as sp
    from trellis2.modules.sparse.conv import config

    from engine.trellis2 import patches

    class PointConv(torch.nn.Linear):
        def __init__(self, ci, co, kernel_size, *_, **__):
            super().__init__(ci, co)

        def forward(self, x):
            return x.replace(super().forward(x.feats))

    monkeypatch.setattr(sp, "SparseConv3d", PointConv)
    torch.manual_seed(3)
    shape = {"model_channels": [32, 16, 8], "latent_channels": 4, "num_blocks": [1, 2, 1]}
    shape |= {"block_type": ["SparseConvNeXtBlock3d"] * 3, "block_args": [{}] * 3}
    shape |= {"up_block_type": ["SparseResBlockC2S3d"] * 2}
    decoders = [vae.SparseUnetVaeDecoder(7, **shape).eval()]
    decoders.append(vae.SparseUnetVaeDecoder(6, pred_subdiv=False, **shape).eval())
    for d in decoders:
        for p in d.parameters():  # zero_module zeroes conv2 and the MLP's output: make them count
            torch.nn.init.normal_(p, std=0.3)
    xyz = torch.unique(torch.randint(0, 8, (120, 3)), dim=0)
    coords = torch.cat([torch.zeros(len(xyz), 1, dtype=torch.int32), xyz.int()], 1)
    x = sp.SparseTensor(torch.randn(len(xyz), 4), coords)

    def decode():
        h, subs = decoders[0](x, return_subs=True)
        return h, decoders[1](x, guide_subs=subs)

    with torch.no_grad():
        want = decode()
        algo = config.FLEX_GEMM_ALGO
        patches.set_low_vram(
            True, "trellis2", gemm=False
        )  # the decoder's part only: no FlexGEMM here
        try:
            assert config.FLEX_GEMM_ALGO == algo
            for chunk in (1, 4096, 2**30):  # one row, a few rows, all rows at a time
                monkeypatch.setattr(patches, "DECODE_CHUNK", chunk)
                for got, ref in zip(decode(), want):
                    assert torch.equal(got.coords, ref.coords)
                    torch.testing.assert_close(got.feats, ref.feats)
        finally:
            patches.set_low_vram(False, "trellis2")
    assert config.FLEX_GEMM_ALGO == algo and not patches.LOW_VRAM
    with torch.no_grad():  # and off again: upstream's own
        torch.testing.assert_close(decode()[0].feats, want[0].feats, rtol=0, atol=0)


def test_explicit_gemm_chunked_matches_the_gather(monkeypatch):
    """18: the submanifold conv a block of rows at a time equals upstream's whole gather + matmul, missing
    neighbours (0xFFFFFFFF) reading zeros, with and without a bias, 1 row to all rows a block."""
    from engine.trellis2 import patches

    torch.manual_seed(4)
    n, ci, co = 37, 5, 3
    feats, weight, bias = torch.randn(n, ci), torch.randn(co, 3, 3, 3, ci), torch.randn(co)
    nmap = torch.randint(0, n, (n, 27))
    nmap[torch.rand(n, 27) < 0.3] = 0xFFFFFFFF
    pad = torch.cat([feats, feats.new_zeros(1, ci)])
    gathered = pad[torch.where(nmap == 0xFFFFFFFF, n, nmap)]  # [n, 27, ci]
    want = torch.einsum("nvc,ovc->no", gathered, weight.reshape(co, 27, ci))
    for chunk in (1, 27 * ci * 4 * 5, 2**30):  # 1 row, 5 rows, all rows a block
        monkeypatch.setattr(patches, "IM2COL_CHUNK", chunk)
        cache = {
            "neighbor_map": nmap.clone()
        }  # FlexGEMM's is uint32: .long() copies; int64 is edited in place
        torch.testing.assert_close(patches.submconv_explicit_chunked(feats, cache, weight), want)
        got = patches.submconv_explicit_chunked(feats, {"neighbor_map": nmap.clone()}, weight, bias)
        torch.testing.assert_close(got, want + bias)
