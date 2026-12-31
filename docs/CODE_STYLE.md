# Code style

- **Readable by a planner who knows a little Python.** Prefer a clear loop to a clever line.
- Names say what things are: `cleaning_hours`, not `co_t`. Include the unit when it is not liters or hours.
- Model names in code match [METHOD](METHOD.md): `x`, `b`, `s`, `short`, `P`, `I`, `B`.
- Each function does one job. Models are built, solved and read in separate functions.
- Public functions have type hints and a short description with units.
- Comments explain why. Constraints get one line in plain words.
- No numbers buried in code. Plant numbers live in `plant.toml`, and experiment settings at the top of `experiments/run.py`.
- Errors say what was wrong and what to do.
- Random numbers always come from a seed passed in by the caller.
- Ruff formats and checks everything.
- Add a dependency only when it saves real work, and note why in [ARCHITECTURE](ARCHITECTURE.md).

## Before a change is accepted

- [ ] Tests and style checks pass
- [ ] No unrelated edits
- [ ] Documents still match the code
- [ ] No personal details, passwords or private paths, including in notebook output
- [ ] Someone other than the author of the code, human or AI, has read it. For AI-written code, that is Oluwadare
