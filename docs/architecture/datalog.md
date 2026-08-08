# Datalog Engine Architecture

The TITAN reasoning engine (`src/titan/datalog/`) evaluates Datalog rules specified in `rules/core.dl`.

---

## Datalog Rules (`rules/core.dl`)

`rules/core.dl` contains ~200 lines of declarative Datalog rules defining domain logic for dependency derivation, cycle detection, dead code detection, and impact calculation.

### Sample Datalog Rules

```prolog
% Direct dependency rule
depends(F, G) :-
    imports_symbol(F, D, _, _, _),
    module(G, D).

% Transitive dependency closure
transitive_depends(F, G) :- depends(F, G).
transitive_depends(F, G) :- depends(F, Z), transitive_depends(Z, G).

% Cyclic import rule
cyclic_import(M1, M2) :-
    depends_module(M1, M2),
    depends_module(M2, M1).
```

---

## Engine Evaluation Characteristics

- **Stratified Fixed-Point Evaluation**: Rules are partitioned into negation-free strata. The engine evaluates each stratum iteratively until no new facts are produced.
- **Termination Guarantee**: Because facts are drawn from a finite domain of interned integers and rules are monotonic, evaluation is guaranteed to terminate.
- **Proof Generation**: The engine records exact rule clause firings during evaluation, enabling instantaneous step-by-step derivation proof trees (`--why`).

---

## Next Steps

- Read **[Dependency Graph Construction](file:///c:/Production%20level%20projects/TITAN/docs/architecture/dependency-graph.md)**.
- Explore **[Provenance Architecture](file:///c:/Production%20level%20projects/TITAN/docs/architecture/provenance.md)**.
