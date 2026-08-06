# sha256-manifest

A small SHA-256 manifest utility for checking directory transfers. It records
regular files in sorted path order and verifies that a received tree still
matches its manifest.

Build a manifest for a directory:

```sh
python -m src.manifest build src/ --out manifest.txt
python -m src.manifest verify src/ manifest.txt
```

Entries are plain text lines of the form `<sha256>  <relative-path>`. The output
file is excluded from its own manifest; extra or missing files are reported
during verification.
