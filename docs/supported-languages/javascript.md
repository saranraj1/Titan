# JavaScript Support Specification

Static extraction details for JavaScript modules (`src/titan/extract/jsextract.py`).

---

## Supported Constructs

- ES6 `import` / `export` statements
- CommonJS `require()` and `module.exports`
- Function and class definitions

---

## Limitations

- Dynamic `require(variable)` is output as `unresolved`.
