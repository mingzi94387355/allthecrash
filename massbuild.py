#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Fast builder for the allthecrash chain (NeoForge 1.21.1).

Unlike .\\build.ps1 (which makes Gradle build every level module with a full
build/moddev tree, ~70 MB per level), this script:

  1. asks Gradle once for the NeoForge compile classpath;
  2. renders the sources of the whole chain into a throw-away workspace;
  3. compiles every level with a single javac invocation;
  4. packs every level into its own jar inside --out;
  5. removes the workspace and Gradle intermediates, so only the jars remain.

Usage
-----
    python massbuild.py                    # levels 0..9 -> dist\\
    python massbuild.py --levels 16        # up to supersupercrash
    python massbuild.py --levels 8 --force # replace dist\\ contents
    python massbuild.py --classpath path\\to\\compile-classpath.txt

The first Gradle call downloads Minecraft / NeoForge artifacts and can take a
few minutes; afterwards the NeoForge pieces are reused from the Gradle cache.

Requirements: a JDK 21 (auto-detected, or set JAVA_HOME) and the generated
level modules (run "python generate.py --levels N" once; this script also
creates them automatically if they are missing).
"""

from __future__ import annotations

import argparse
import glob
import os
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import generate as gen  # noqa: E402  (reuse templates + gradle.properties)

WORKSPACE = ROOT / ".massbuild"
CLASSPATH_FILE = ROOT / "build" / "massbuild" / "compile-classpath.txt"

JAR_ENTRY_MANIFEST = "META-INF/MANIFEST.MF"
JAR_ENTRY_TOML = "META-INF/neoforge.mods.toml"


# --------------------------------------------------------------------------
# Environment helpers
# --------------------------------------------------------------------------

def find_jdk21() -> Path:
    """Locate a JDK 21 installation (Gradle and javac both need it)."""
    candidates: list[Path] = []
    if os.environ.get("JAVA_HOME"):
        candidates.append(Path(os.environ["JAVA_HOME"]))

    patterns = [
        r"C:\Program Files\Java\jdk-21*",
        r"C:\Program Files\Eclipse Adoptium\jdk-21*",
        r"C:\Program Files\Zulu\zulu-21*",
        r"C:\Program Files\Microsoft\jdk-21*",
        str(Path.home() / "AppData/Local/Programs/Eclipse Adoptium/jdk-21*"),
    ]
    for pattern in patterns:
        candidates.extend(Path(p) for p in glob.glob(pattern))

    seen: set[Path] = set()
    unique: list[Path] = []
    for candidate in candidates:
        resolved = candidate.resolve()
        if resolved not in seen:
            seen.add(resolved)
            unique.append(resolved)

    for candidate in unique:
        javac = candidate / "bin" / "javac.exe"
        java = candidate / "bin" / "java.exe"
        if not (javac.is_file() and java.is_file()):
            continue
        release = candidate / "release"
        if release.is_file():
            try:
                if 'JAVA_VERSION="21' in release.read_text(encoding="utf-8", errors="ignore"):
                    return candidate
            except OSError:
                pass
            continue

    on_path = shutil.which("javac")
    if on_path:
        return Path(on_path).resolve().parent.parent

    raise SystemExit("error: JDK 21 not found. Install one or point JAVA_HOME at it.")


def gradle_env(jdk: Path) -> dict[str, str]:
    env = os.environ.copy()
    env["JAVA_HOME"] = str(jdk)
    env["PATH"] = str(jdk / "bin") + os.pathsep + env.get("PATH", "")
    return env


def ensure_modules(max_level: int, props: dict[str, str]) -> None:
    """Make sure every level module and settings.gradle exist for Gradle."""
    levels = list(range(0, max_level + 1))
    missing = [i for i in levels if not (ROOT / gen.level_name(i)).is_dir()]
    if missing:
        print(f"      generating {len(missing)} missing level module(s) first ...", flush=True)
        for level in levels:
            gen.write_module(level, props, max_level)
        gen.write_settings(levels)


def resolve_classpath(jdk: Path, max_level: int, props: dict[str, str]) -> str:
    """Run Gradle once to get the NeoForge compile classpath."""
    ensure_modules(max_level, props)

    print("[1/5] resolving NeoForge compile classpath via Gradle ...", flush=True)
    started = time.monotonic()
    process = subprocess.run(
        [
            str(ROOT / "gradlew.bat"),
            "-q",
            "--console=plain",
            # A single-use daemon exits after the task, so it does not keep the
            # generated NeoForge jars locked when we delete the build folders.
            "--no-daemon",
            "writeCompileClasspath",
        ],
        cwd=ROOT,
        env=gradle_env(jdk),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=1800,
    )
    if process.returncode != 0:
        sys.stderr.write(process.stdout[-6000:])
        sys.stderr.write(process.stderr[-6000:])
        raise SystemExit("error: Gradle could not resolve the compile classpath.")
    if not CLASSPATH_FILE.is_file():
        raise SystemExit(f"error: {CLASSPATH_FILE} was not created.")

    classpath = CLASSPATH_FILE.read_text(encoding="utf-8").strip()
    entries = classpath.split(";") if classpath else []
    missing = [entry for entry in entries if entry and not Path(entry).exists()]
    if missing:
        raise SystemExit("error: classpath entries are missing, e.g. " + missing[0])
    print(
        f"      {len(entries)} entries, {len(classpath):,} chars "
        f"({time.monotonic() - started:.1f}s)",
        flush=True,
    )
    return classpath


# --------------------------------------------------------------------------
# Rendering / compiling
# --------------------------------------------------------------------------

def render_sources(levels: list[int], props: dict[str, str], max_level: int, src_root: Path) -> list[Path]:
    """Write every level's .java files into src_root; return their paths."""
    java_files: list[Path] = []

    for level in levels:
        files = gen.render_module(level, props, max_level)
        for relative, content in files.items():
            try:
                inner = relative.relative_to(Path("src/main"))
            except ValueError:
                continue  # build.gradle - not needed for the mass build
            target = src_root / inner
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("w", encoding="utf-8", newline="\n") as handle:
                handle.write(content)
            if target.suffix == ".java":
                java_files.append(target)

    return java_files


def compile_sources(jdk: Path, java_files: list[Path], classpath: str, classes_dir: Path) -> Path:
    classes_dir.mkdir(parents=True, exist_ok=True)

    def quote(path: str) -> str:
        return f'"{path}"' if " " in path else path

    args_file = classes_dir.parent / "javac.args"
    lines = [
        "-d", quote(str(classes_dir.resolve())),
        "-encoding", "UTF-8",
        "-proc:none",
        "-nowarn",
        "-g",
    ]
    lines.extend(quote(p.resolve().as_posix()) for p in java_files)
    args_file.write_text("\n".join(lines), encoding="utf-8")

    env = gradle_env(jdk)
    env["CLASSPATH"] = classpath  # keeps the long classpath out of the command line

    process = subprocess.run(
        [str(jdk / "bin" / "javac.exe"), "-J-Xmx768m", f"@{args_file}"],
        cwd=classes_dir.parent,
        env=env,
        capture_output=True,
        text=False,
        timeout=3600,
    )
    if process.returncode != 0:
        sys.stderr.write(process.stdout.decode("utf-8", "replace")[-8000:])
        sys.stderr.write(process.stderr.decode("utf-8", "replace")[-8000:])
        raise RuntimeError("javac failed")

    return classes_dir


# --------------------------------------------------------------------------
# Packaging
# --------------------------------------------------------------------------

def manifest_for(mod_id: str, props: dict[str, str]) -> str:
    return (
        "Manifest-Version: 1.0\r\n"
        f"Implementation-Title: {mod_id}\r\n"
        f"Implementation-Version: {props['mod_version']}\r\n"
        "\r\n"
    )


def toml_for(level: int, props: dict[str, str], max_level: int) -> str:
    relative = Path("src/main/resources") / JAR_ENTRY_TOML
    return gen.render_module(level, props, max_level)[relative]


def package_jars(levels: list[int], props: dict[str, str], max_level: int,
                 classes_dir: Path, out_dir: Path) -> list[Path]:
    print(f"[4/5] packing {len(levels):,} jars into {out_dir} ...", flush=True)
    started = time.monotonic()
    out_dir.mkdir(parents=True, exist_ok=True)
    jars: list[Path] = []

    for level in levels:
        mod_id = gen.level_name(level)
        package = f"{props['allthecrash_package_root']}.{mod_id}"
        package_dir = classes_dir / Path(*package.split("."))
        if not package_dir.is_dir():
            raise SystemExit(f"error: no compiled classes for {mod_id}")

        jar_path = out_dir / f"{mod_id}-{props['mod_version']}.jar"
        with zipfile.ZipFile(jar_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
            archive.writestr(JAR_ENTRY_MANIFEST, manifest_for(mod_id, props))
            for class_file in sorted(package_dir.rglob("*.class")):
                archive.write(class_file, class_file.relative_to(classes_dir).as_posix())
            archive.writestr(JAR_ENTRY_TOML, toml_for(level, props, max_level))
        jars.append(jar_path)

    print(f"      {len(jars):,} jars in {time.monotonic() - started:.1f}s", flush=True)
    return jars


# --------------------------------------------------------------------------
# Verification / cleanup
# --------------------------------------------------------------------------

def validate(jars: list[Path], max_level: int, props: dict[str, str], sample_size: int = 25) -> None:
    print("[5/5] validating ...", flush=True)
    names = {jar.name for jar in jars}
    if len(names) != len(jars):
        raise SystemExit("error: duplicate jar names were produced.")

    import random
    random.seed(930211)
    sample = random.sample(jars, min(sample_size, len(jars)))
    for jar in sample:
        mod_id = jar.name[: -len(f"-{props['mod_version']}.jar")]
        level = next(i for i in range(0, max_level + 1) if gen.level_name(i) == mod_id)
        with zipfile.ZipFile(jar) as archive:
            bad = archive.testzip()
            if bad is not None:
                raise SystemExit(f"error: corrupt entry {bad} in {jar.name}")
            entries = set(archive.namelist())
            package = f"{props['allthecrash_package_root']}.{mod_id}"
            expected_class = package.replace(".", "/") + "/AllTheCrash.class"
            if expected_class not in entries:
                raise SystemExit(f"error: {jar.name} is missing {expected_class}")
            if JAR_ENTRY_TOML not in entries or JAR_ENTRY_MANIFEST not in entries:
                raise SystemExit(f"error: {jar.name} is missing metadata entries")
            toml = archive.read(JAR_ENTRY_TOML).decode("utf-8")
            if f'modId = "{mod_id}"' not in toml:
                raise SystemExit(f"error: {jar.name} has a mismatching modId")
            if archive.read(expected_class)[:4] != b"\xca\xfe\xba\xbe":
                raise SystemExit(f"error: {jar.name} contains an invalid class file")

    total_bytes = sum(jar.stat().st_size for jar in jars)
    print(
        f"      {len(jars):,} jars, {total_bytes / 1024 / 1024:.2f} MB, "
        f"{len(sample)} sampled jars look valid",
        flush=True,
    )


def remove_tree(path: Path, attempts: int = 8) -> bool:
    for _ in range(attempts):
        shutil.rmtree(path, ignore_errors=True)
        if not path.exists():
            return True
        time.sleep(0.5)
    return not path.exists()


def cleanup(clean_module_builds: bool) -> None:
    remove_tree(WORKSPACE)
    leftovers: list[Path] = []
    if clean_module_builds:
        for level in range(0, 512):
            build_dir = ROOT / gen.level_name(level) / "build"
            if build_dir.exists() and not remove_tree(build_dir):
                leftovers.append(build_dir)
    remove_tree(ROOT / "build")
    if leftovers:
        print(
            "warning: could not delete " + ", ".join(str(p) for p in leftovers)
            + " (still in use by another process).",
            flush=True,
        )


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------

def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build the nested allthecrash prank mods, leaving only jars behind.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--levels", type=int, default=gen.DEFAULT_MAX_LEVEL,
                        help="highest level to build (0 = allthecrash only)")
    parser.add_argument("--out", type=Path, default=ROOT / "dist",
                        help="output directory for the jars")
    parser.add_argument("--force", action="store_true",
                        help="delete existing files in --out first")
    parser.add_argument("--keep-builds", action="store_true",
                        help="do not delete level build directories after the build")
    parser.add_argument("--classpath", type=Path,
                        help="reuse a previously dumped compile-classpath.txt")
    parser.add_argument("--no-validate", action="store_true",
                        help="skip jar validation")
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    if args.levels < 0:
        raise SystemExit("error: --levels must be >= 0")

    started = time.monotonic()
    out_dir = args.out.resolve()
    if out_dir.exists() and any(out_dir.iterdir()):
        if not args.force:
            raise SystemExit(f"error: {out_dir} is not empty; pass --force to replace its contents.")
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    jdk = find_jdk21()
    print(f"JDK 21: {jdk}", flush=True)
    props = gen.load_properties()
    levels = list(range(0, args.levels + 1))
    print(f"building {len(levels)} chain levels (0..{args.levels}), {len(levels)} jars", flush=True)

    shutil.rmtree(WORKSPACE, ignore_errors=True)
    WORKSPACE.mkdir(parents=True, exist_ok=True)

    try:
        if args.classpath:
            classpath = args.classpath.resolve().read_text(encoding="utf-8").strip()
            print("[1/5] using supplied compile classpath", flush=True)
        else:
            classpath = resolve_classpath(jdk, args.levels, props)

        print("[2/5] rendering sources ...", flush=True)
        java_files = render_sources(levels, props, args.levels, WORKSPACE / "src")

        print(f"[3/5] compiling {len(java_files)} java file(s) ...", flush=True)
        classes_dir = compile_sources(jdk, java_files, classpath, WORKSPACE / "classes")
        shutil.rmtree(WORKSPACE / "src", ignore_errors=True)

        jars = package_jars(levels, props, args.levels, classes_dir, out_dir)
        if not args.no_validate:
            validate(jars, args.levels, props)
    finally:
        cleanup(clean_module_builds=not args.keep_builds)

    elapsed = time.monotonic() - started
    print()
    print(f"done in {elapsed:.1f}s: {len(levels)} jars in {out_dir}")
    if len(levels) <= 20:
        for level in levels:
            print(f"  {gen.level_name(level):42s} ({gen.level_kind(level)})")
    else:
        for level in levels[:5]:
            print(f"  {gen.level_name(level):42s} ({gen.level_kind(level)})")
        print(f"  ... ({len(levels) - 8} more levels) ...")
        for level in levels[-3:]:
            print(f"  {gen.level_name(level):42s} ({gen.level_kind(level)})")
    print("workspace and build intermediates were removed; only the jars remain.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
