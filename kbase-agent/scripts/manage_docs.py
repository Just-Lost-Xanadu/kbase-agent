"""本地文档维护。先停止服务，批量操作结束后执行 index_docs.py --sync。"""
import argparse
import hashlib
import os
import shutil
import sys
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.retrieval.loader import SUPPORTED_EXTS, _extract
from app.retrieval.pipeline import DEFAULT_DOCS_DIR


def digest(path: Path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def manage(folder: Path, action: str, value: str) -> str:
    source = Path(value)
    name = source.name
    if (not name or name.startswith("_") or source.suffix.lower() not in SUPPORTED_EXTS
            or any(ch in name for ch in "【】\r\n:") or (action == "remove" and value != name)):
        raise ValueError("请使用支持的文档文件名，移除时只填文件名")
    target = folder / name
    if target.is_symlink():
        raise ValueError("不能修改链接文件")
    if action == "remove":
        if not target.is_file():
            raise FileNotFoundError(name)
        backup = folder.parent / "raw" / "archive" / uuid4().hex / name
        backup.parent.mkdir(parents=True)
        target.rename(backup)
        return f"已移出资料目录，备份位于 {backup}"
    if not source.is_file() or not _extract(source):
        raise ValueError("找不到文件或解析结果为空")
    fingerprint = digest(source)
    for other in folder.iterdir():
        if (other.is_file() and not other.name.startswith("_") and other.suffix.lower() in SUPPORTED_EXTS
                and digest(other) == fingerprint):
            return f"内容相同，保留 {other.name}"
    if target.exists() and action != "update":
        raise ValueError("已有同名文件，确认替换时使用 update")
    if action == "update" and not target.is_file():
        raise FileNotFoundError(name)
    tmp = folder / ("_" + uuid4().hex + ".tmp")
    try:
        shutil.copyfile(source, tmp)
        os.replace(tmp, target)
    finally:
        tmp.unlink(missing_ok=True)
    return f"已写入 {name}"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["add", "update", "remove"])
    parser.add_argument("file")
    args = parser.parse_args()
    print(manage(DEFAULT_DOCS_DIR, args.action, args.file))
    print("执行 python scripts/index_docs.py --sync 发布变更")
