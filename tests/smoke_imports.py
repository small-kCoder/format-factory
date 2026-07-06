"""Smoke test: import every public module to catch import errors early."""
import sys
sys.path.insert(0, '.')

MODULES = [
    "format_factory",
    "format_factory.app",
    "format_factory.utils.config",
    "format_factory.utils.ffmpeg_helper",
    "format_factory.utils.logger",
    "format_factory.engine.video",
    "format_factory.engine.audio",
    "format_factory.engine.image",
    "format_factory.core.task_manager",
    "format_factory.core.worker",
    "format_factory.ui.main_window",
    "format_factory.ui.complete_dialog",
]

fail = 0
for m in MODULES:
    try:
        __import__(m)
        print(f"  OK  {m}")
    except Exception as e:
        print(f"  FAIL {m}: {type(e).__name__}: {e}")
        fail += 1

print(f"\n{fail} failures, {len(MODULES)-fail}/{len(MODULES)} passed")
sys.exit(fail)
