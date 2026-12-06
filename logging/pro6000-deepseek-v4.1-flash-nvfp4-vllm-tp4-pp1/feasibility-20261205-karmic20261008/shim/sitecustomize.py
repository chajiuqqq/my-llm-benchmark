"""matmul_ogs 兼容层。

karmic-kraken-beta-20261008.2 镜像内置的系统级 triton_kernels 为
1.0.0+git4c7e62b7.nv26.8，同样把 matmul_ogs.py 改名为 matmul.py
（已用 importlib 核实 find_spec("triton_kernels.matmul_ogs") 为 False）；
而 vLLM 的 fused_moe 仍按旧名导入：

    from triton_kernels.matmul_ogs import PrecisionConfig

导致 MXFP4/NVFP4 路径启动失败（No module named 'triton_kernels.matmul_ogs'）。
这里在导入期把新版 matmul 暴露为 matmul_ogs，不修改镜像本体。
"""
import sys
import types

try:
    import triton_kernels.matmul as _matmul
except Exception:  # 系统级包不可用时不做处理，交由原始报错暴露问题
    _matmul = None

if _matmul is not None and "triton_kernels.matmul_ogs" not in sys.modules:
    _shim = types.ModuleType("triton_kernels.matmul_ogs")
    _shim.__dict__.update(_matmul.__dict__)
    _shim.__file__ = getattr(_matmul, "__file__", None)
    sys.modules["triton_kernels.matmul_ogs"] = _shim
    try:
        import triton_kernels as _pkg

        _pkg.matmul_ogs = _shim
    except Exception:
        pass
