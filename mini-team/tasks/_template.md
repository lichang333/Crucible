# Task <ID>: <Short Title>

- Status: Draft
- Group: TBD
- Entrypoint: `python tool.py ...`

## Requirements

Plain-language specification shown to the agent. State clearly:

- What the program does
- Command-line arguments
- Which files or stdin it reads, and which files or stdout it writes
- Behavior for encoding, sorting, and empty input
- Exit codes on error

Do not include implementation steps or the expected outputs below.

## Acceptance

For evaluation only. Three to five cases per task: one normal input, one edge case, and one case expected to fail.

### Case 1: <Name>

Setup:

```text
(full contents of the input file, or "no file")
```

Command:

```text
python tool.py ...
```

Expected:

- Exit code: 0
- Stdout equals exactly:

```text
(explicitly note trailing newline; write "empty" if there is no output)
```

- Stderr: empty
- Other files: (write "none" if there are none)
