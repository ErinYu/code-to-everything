"""Package only the inputs of the preprint. Keep the original report separate."""
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
TARGET = HERE.parents[1]/"output/arxiv/code2everything-inference.zip"
SOURCES = ("main.tex", "measurements.tex", "evidence.tex", "evaluation.tex", "results.tex", "references.tex")


def package():
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(TARGET, "w") as archive:
        for name in SOURCES:
            info = ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, (HERE/name).read_bytes(), compress_type=ZIP_DEFLATED, compresslevel=9)
    with ZipFile(TARGET) as archive:
        if archive.testzip() or tuple(archive.namelist()) != SOURCES:
            raise ValueError("Invalid source package")
    print(TARGET)


if __name__ == "__main__":
    package()
