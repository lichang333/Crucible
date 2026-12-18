# Multi-Agent Mini-Team

Implemented step by step here according to [implementation-plan.md](implementation-plan.md) in this directory. Code, logs, and evaluations all stay in the MoA repository.

Current step: Step 1. Author ten small CLI tasks with acceptance criteria and hand-implement each one to confirm feasibility.

Division of work:

- Ellery writes the requirements, acceptance cases, and hand-written reference implementations.
- Collaboratively verify whether the acceptance criteria unambiguously determine pass/fail, and investigate together whenever an implementation and acceptance criterion diverge.

Conventions:

- Language: Python 3, standard library only. Update this rule first before changing the language.
- The `## Requirements` section is the prompt shown to the agent later. It specifies the command, inputs, and outputs clearly, without prescribing implementation steps.
- The `## Acceptance` section contains the evaluation ground truth and is omitted from the agent prompt.
- Hand-written reference implementations live in `reference/<id>/` to verify that each task is achievable.
- The planned debug group is 04, 05, and 08; the rest are held-out. Group assignments remain tentative until hand-verification passes.
