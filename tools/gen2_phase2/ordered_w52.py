"""Lab only: the unchanged large W52 acceptance with the existing chronological package.

    PYTHONPATH=src:.:tools/gen2_phase2 python -m pytest -p ordered_w52 -s \\
        tests/api/test_gen2_ordinary_template_large_campaign.py -k eight
"""


def pytest_collection_modifyitems(items):
    for module in {item.module for item in items}:
        former = module._campaign
        module._campaign = lambda former=former: former().model_copy(
            update={"schema_version": "synthetic_ordinary_chronological_package.v1"})
