"""Compare host, explicit kernel and oracle using real domain modules."""

import argparse
import json

from tools.rng_v3 import model_trials


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--benchmark", action="store_true")
    parser.add_argument("--native", action="store_true")
    parser.add_argument("--accelerate", action="store_true")
    print(json.dumps(model_trials.run(parser.parse_args()), indent=2))


if __name__ == "__main__":
    main()
