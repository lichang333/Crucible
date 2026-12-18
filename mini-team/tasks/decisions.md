# Accepted Step 1 Specification Revisions

These rules apply to tasks 02–04 and 06–10. Before writing a task into `tasks/`, update its requirements to match these decisions. Task 05 is already written in `05.md` per the frozen specification.

Planned debug group: 04, 05, 08. The rest are reserved for final evaluation. There is no separate split into public and hidden test cases.

## General Conventions

- Validation order: argument count, non-file argument format, whether the filename contains `/` or `\`, whether the file exists, and file contents.
- When a filename contains a directory separator, treat it as input file not found.
- When reading line by line, a single trailing newline at EOF does not count as an empty line. Input lines allow LF or CRLF. Output line endings are always LF.

## Task-Specific Rules

- 02: Scores and `minimum_score` use canonical decimal form; leading `+` and leading zeros are rejected. CSV fields are quoted only when they contain commas, double quotes, or newlines.
- 03, 09: JSON fields requiring integers accept only JSON integers without decimal points or exponents. `25.0` and `2e1` are invalid. Booleans cannot be treated as integers.
- 04: Each line is counted once; duplicate filenames are not deduplicated. When nothing follows the last dot, the extension is `(none)`.
- 06: Date, time, level, and message are separated by exactly one ASCII space each. The message may contain multiple internal spaces, must contain at least one non-whitespace character, and cannot span multiple lines.
- 07: Empty lines raise an error rather than being skipped. Nested object keys preserve input order. `value` still permits any valid JSON, including decimals and scientific notation.
- 08: Quantities reject leading zeros and `-0`. Outputs use canonical decimal form.
- 10: No `%` interpolation. After stripping leading whitespace, lines starting with `#` or `;` are comments. Section names are trimmed of leading/trailing whitespace, and empty names are invalid. Sections with no keys are omitted from output. Duplicate sections within the same file are errors; the same section appearing across the two files merges cleanly. Unrecognized lines raise an error.
