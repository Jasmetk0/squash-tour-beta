"""Do Master seeds stay apart and do byes go to the top seeds? 60 draws for each size."""

from beta_engine.domain.tournaments import draw_authority as draws


def main():
    checked = violations = 0
    for size in (8, 16, 32, 64, 128):
        seeds = size // 4
        for draw_seed in range(60):
            checked += 1
            lines = draws._master_seed_positions(bracket_size=size, seed_count=seeds, draw_seed=draw_seed,
                                                 event_id="audit", draw_scope="main")
            top = 2
            while top <= seeds:  # the first `top` seeds must fall into `top` different sections
                violations += len({(lines[seed] - 1) // (size // top) for seed in range(1, top + 1)}) != top
                top *= 2
            byes = 1
            while byes <= seeds:  # full bye tiers belong exactly to the best seeds
                free = draws._choose_master_bye_positions(bracket_size=size, explicit_byes=byes,
                                                          occupied_positions=set(lines.values()))
                rested = {draws._paired_slot(line) for line in free}
                violations += {seed for seed, line in lines.items() if line in rested} != set(range(1, byes + 1))
                byes *= 2
    print(f"{checked} draws checked, {violations} violations")


if __name__ == "__main__":
    main()
