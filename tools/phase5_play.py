"""Sample one real play week in D before choosing any optimization.

Uses the external, pinned #2161 driver and #2096 schedule. The fixture is synthetic.
"""

import cProfile
import json
from pathlib import Path
import pstats
from types import SimpleNamespace

from gen2_controlled_bench import matrix as m
from gen2_controlled_bench import segment


def label(location):
    file, line, name = location
    module = file.split("/src/")[-1] if "/src/" in file else Path(file).name
    return f"{module}:{line}:{name}"


def summarize(profile):
    rows = []
    for location, (_, calls, own, cumulative, sources) in pstats.Stats(profile).stats.items():
        callers = sorted(sources.items(), key=lambda item: item[1][3], reverse=True)
        rows.append(dict(
            where=label(location), n=calls, exclusive=round(own, 5), inclusive=round(cumulative, 5),
            callers=[[label(key), round(values[3], 5)] for key, values in callers[:4]],
        ))
    report = {}
    for key in ("exclusive", "inclusive"):
        rows.sort(key=lambda x: -x[key])
        report[key] = rows[:80]
        print(key, json.dumps([list(r.values())[:4] for r in rows[:30]]))
    return report


def main():
    directory = Path.cwd().parent
    pins = dict(control="6c25b8b53279f75753b8b87efe826b9e59451675", schedule=m.SCHEDULE,
                benchmark="2be5d39e682824e14a43f304174f6880659f87dc")
    assert all(m.commit(directory / folder) == sha for folder, sha in pins.items())
    out = directory / "evidence"
    out.mkdir()
    args = SimpleNamespace(population=256, width=52, editions=8, size=8, block=4,
                           mode="segment", weeks=4, database=directory / "fixture.sqlite")
    args.out, args.trees = out, directory
    m.MODES['D'] = ('control', 0, 'full', 0)
    m.launch(args, args.database, m.Segment('D', 'prepare', mode='prepare'))
    source = m.sha(args.database)
    working = directory / "profile.sqlite"
    m.verified_copy(args.database, working, source)
    print("SOURCE_HASH", source)
    args.database = working
    driver = segment.Driver(args)
    try:
        # W1 has two small draws. W2 creates the W4 editions. Profile W3 and W4.
        driver.measure(0)
        driver.measure(1)
        profiler = cProfile.Profile()
        for index in (2, 3):
            profiler.runcall(driver.measure, index)
            print("MEASURED", index+1, len(driver.commands), len(driver.matches),
                  len(driver.saved), driver.rt.head_root, dict(driver.store.serial_encoding_stats))
        assert driver.store.serial_encoding_stats["calls"] > 0
    finally:
        driver.close()
    report = summarize(profiler)
    report.update(input_sha256=source, pins=pins, segment=m.sha(m.SEGMENT))
    (out / "profile.json").write_text(json.dumps(report, indent=2))
    assert m.sha(directory / "fixture.sqlite") == source


if __name__ == "__main__":
    main()
