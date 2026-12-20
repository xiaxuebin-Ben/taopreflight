# Security

TaoPreflight is read-only and offline: it never writes to the audited
repo, never touches the network, and redacts secret values in all
output formats (evidence shows file:line and pattern name only).

Found a false negative (a committed secret we miss) or a way to make
the auditor leak a value? Open a GitHub issue with a synthetic
reproduction — never paste a real key. If a real key was committed to
your repo, rotate it first; deleting the line is not enough.
