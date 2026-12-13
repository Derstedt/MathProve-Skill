# Proof strategies for a specific obstruction

Use just the section that addresses the gap. Write the implication back to the goal first. If it fails, save the witness and make the missing implication the next lemma. Simple proofs need no plan.

## Bridge: change representation without losing the conclusion

When changing fields, coordinates, projections or truncation order, write $X \xrightarrow{f} Y$, the property transported, what $f$ forgets and what a result in $Y$ must imply in $X$.

- **Transport a finite witness.** For rank at least $r$, exhibit a nonzero $r$-minor and show its determinant survives the map. An embedding preserves nonzero scalars; specialization can kill them. Check denominators too. For jets, prove a uniform order on the stated family: every $t^m$ has a nonzero finite jet, but no fixed truncation detects them all.
- **Compute what survives.** For a finite-dimensional solution space $S$ and linear projection $p$, use $\dim p(S)=\dim S-\dim(S\cap\ker p)$. A large $S$ may project to zero. To detect a surviving vector by a functional $L$, prove $p(S)\not\subseteq\ker L$. For a nondegenerate pairing on a space with a fixed basis, prove full rank of the pairing matrix, not just one nonzero entry.
- **Choose once.** On the candidate set $\{(1,0),(0,1)\}$ each coordinate can be nonzero, but not both on the same candidate. If several tests must pass together, prove their good sets intersect. For a finite nonempty set, one sufficient lemma is that the sum of the bad-set sizes is strictly smaller than the set size.

### Arithmetic tensors: separate the two errors

Use the following manuscript claim as a candidate lemma. Before relying on its conclusion, justify the bound or make that dependency explicit and conditional. It is not a general invariant of tensor categories.

Fix a nonempty finite set of planar sites, each with a finite-dimensional complex space and a chosen basis. For a product $Y$ of independent indices of sizes $d_\nu$, each shared diagonally on a nonempty site set $I_\nu$, compute $w(Y)=\sum_\nu\Delta(I_\nu)\log_2 d_\nu$. Here $\Delta$ is half the convex hull perimeter (segment: its length; singleton: zero). A restriction uses one linear map per site, jointly on its local factors. Between such products it cannot increase $w$.

For $Y=Z+G+L$, check the grid $Z\in 2^{-b}\mathbb Z$ and divisibility $G\in 2^q\mathbb Z$ entrywise, with integers $b\ge0$, $q\ge1$. Measure the relative Frobenius error $r=\|L\|_F/\|Y\|_F$ separately. The finite estimate assumes $\log_2(1+3r)+b/(b+q)<1$.

For fixed $Y$, write $Y^{\otimes n}=Z_n+G_n+L_n$ with those entrywise conditions. If $Z_n$ is a sum of $2^{o(n)}$ restrictions of products of wires (two-site indices) on the same sites, prove both $\|L_n\|_F/\|Y\|_F^n\to0$ and $b_n/q_n\to0$. Then some input product costs at least $nw(Y)-o(n)$. Taking $b_n=q_n$ fails this scale test even when $L_n=0$.

See `openai/math` group 382, `preprints/Arithmetic-tensor-geometry-December-11-2026/build/main.tex:157–205` (network and asymptotic bound), lines 234–267 (finite two-error estimate).

### Worked transfer: the braid relation is not invertibility

Fix a basis of a nonzero finite-dimensional space over a field $K$. Let $A,B$ be square matrices in that basis with entries in $K[q,q^{-1}]$ supported in $[-d,d]$, $d$ a nonnegative integer. Put $D=ABA-BAB$. Each summand in an entry is a product of three entries, so its exponents lie in $[-3d,3d]$. Hence each entry of $q^{3d}D$ is a polynomial of degree at most $6d$ (or zero).

**Next lemma:** evaluation at $6d+1$ distinct nonzero points of $K$ is injective on Laurent polynomials supported in $[-3d,3d]$. Exact agreement of the two products there gives more roots than the degree bound for every cleared entry. Each vanishes identically; cancel the unit $q^{3d}$ in the Laurent ring. If $K$ has too few points, justify an extension and descent or compare coefficients directly. With only $6d$ distinct nonzero points $a_i$, the nonzero Laurent polynomial $q^{-3d}\prod_{i=1}^{6d}(q-a_i)$ has the required support and vanishes on the sample. Floating-point agreement or an unproved support bound does not supply this argument.

For a braid **group** representation at a specialization, check invertibility separately. Taking $A=B=(q-1)I$ satisfies the relation identically but gives zero operators at $q=1$. Register the relation and the nonvanishing of the required determinants as distinct goals; do not infer the second from the first.

## Effective: turn an existence claim into a complete search

Distinguish existence, an explicit bound, a uniform algorithm on encoded inputs, construction of the output and an actual run. For **all** maximizers of a score $F$, prove the following before calling a finite scan exhaustive.

1. **Coverage.** Fix the admissible inputs and a feasible witness with score $m$. Derive a computable cutoff with $F<m$ outside it, and enumerate every admissible candidate inside, including the endpoint. A tail bound of $1$ allows a winner of $3/4$ beyond a current $1/2$; even $F\le m$ can lose ties.
2. **Correctness.** For primitive positive sums $a+b=c$ and $\varepsilon=u/v$ with positive integers $u,v$, consider $F=c/\operatorname{rad}(abc)^{1+\varepsilon}$, where the radical multiplies distinct prime divisors. For each retained $c\ge2$, take $1\le a<c$, $\gcd(a,c)=1$, $b=c-a$. Compare $F^v=c^v/\operatorname{rad}(abc)^{u+v}$ by integer cross-products: denominators are positive and the power is strictly increasing on nonnegative scores. Replace the winner list on a strict improvement and append on equality.
3. **Termination.** Prove the cutoff calculation, enumeration, factorization and comparisons halt on the promised domain. A partial recursive solver may halt on valid encodings without deciding validity. Even primitive recursion gives no practical runtime guarantee. Record measured inputs, command, outputs and limits in `assets/v9/templates/experiment-record.json` (skill-relative), not as a universal bound.

**Next lemma:** for the example, the witness $(1,1,2)$ scores $2^{-\varepsilon}$. If a bound at $\varepsilon/2$ gives $c\le\operatorname{rad}(abc)^{1+\varepsilon/2}$ beyond a computable threshold, enlarge the cutoff to at least $2^{\lceil 2+\varepsilon\rceil}$. Then beyond it $F\le c^{-\varepsilon/(2+\varepsilon)}<2^{-\varepsilon}$. The half-increment bound is an input to prove or cite, not an observation from the scan.

## Comparison: make upper and lower bounds meet

For a contradiction, start with $R\le G(s,w)\le B<R$. Fix the parameters, normalization, admissibility of $w$ and scale filter for **one** quantity $G$. Under the negated goal, seek:

- **Upper:** a finite $B$ independent of $s,w,R$ such that eventually, whenever $P(s)$ holds, every admissible $w$ has $G(s,w)\le B$.
- **Lower:** after fixing those same parameters and $B$, choose $R>B$ and eventually construct an admissible $w$ with $G(s,w)\ge R$.
- **Alignment (next lemma):** prove $P$ holds frequently in that filter, hence meets the intersection of the two eventual sets. Apply the upper bound to the very witness from the lower bound. Two merely frequent sets can be disjoint (even and odd integers at infinity). A bound depending on the chosen $R$ can also defeat the contradiction.

A constant upper bound suffices here; proving decay may waste the difficult step. If the goal itself asks for decay, boundedness is not enough (take $G=1$). Check domains before aligning expressions: a Dirichlet series evaluated outside convergence with a library default is not thereby its analytic continuation. Regularity off a line does not exclude a pole on it.

## Reading pointers, not replay evidence

Paths below are relative to `openai/math` (reading snapshot `0a7d702b`, not a required dependency). These are patterns to inspect under their own hypotheses, not a replay of the papers or Comparator checks.

- **382:** `preprints/The-p-adic-Schanuel-conjecture-December-11-2026/build/main.tex:1893` (Uniform contact, with a motion hypothesis) and `:2608` (kernel before eliminating witnesses). The dimension calculation above is a linear model, not a substitute for the manuscript's length argument. `lean/docs/382.md:24` excludes general tensor bounds from the Comparator statements.
- **383:** `preprints/The-abc-conjecture-December-11-2026/build/main.tex:5046` (strict tail) and `lean/OAI/NumberTheory/ABC/Effective/Search.lean:67` (`compareLE_iff`; `mem_winners_global` at line 97 assumes `LogRadicalBound`). Separately, `lean/OAI/NumberTheory/EffectiveVojta/SolverTheorems.lean:376` gives `solve_correct` under `Encoded`, not totality on arbitrary inputs.
- **384:** `preprints/The-extended-Riemann-hypothesis-for-Dedekind-zeta-functions-December-11-2026/build/main.tex:2977` bounds normalized excess from above by $o(1)$. Under adjusted admissibility conditions, `lean/OAI/NumberTheory/ExtendedRiemannHypothesis/Activation/Statement.lean:27` uses a constant bound; `lean/OAI/NumberTheory/ExtendedRiemannHypothesis/Comparison/CriticalLine.lean:22` uses the same prices $H,J$ for both sides. This closing argument does not identify the two intermediate statements.

## Optional plan record

Attach `proof_strategy` only to a node that uses it. Give nonblank `parameters` (fixed and varying quantities, choice order and constant dependencies) and `boundary` (a counterexample or probe). Map **exactly** the following `obligations` to direct `depends_on` IDs: `bridge` → `transport`, `return`; `effective` → `coverage`, `correctness`, `termination`; `comparison` → `upper`, `lower`, `alignment`. One lemma can serve several obligations; combine different strategies on separate nodes.

This complete elementary plan targets only the relation. Replace `r:1` with the current run's revision ID before registration.

```json
{
  "spec_hash": "r:1",
  "target": "braid",
  "nodes": [
    {
      "id": "clear",
      "statement": "For square Laurent matrices A,B over one field with exponents in [-d,d], q^(3d)(ABA-BAB) has polynomial entries of degree at most 6d or zero.",
      "depends_on": []
    },
    {
      "id": "roots",
      "statement": "If q^(3d) f is polynomial of degree at most 6d or zero and Laurent f vanishes at 6d+1 distinct nonzero field points, then f=0 by the root bound and cancellation.",
      "depends_on": []
    },
    {
      "id": "braid",
      "statement": "With the support bound of clear, exact equality ABA=BAB at 6d+1 distinct nonzero points implies the Laurent matrix identity.",
      "depends_on": ["clear", "roots"],
      "proof_strategy": {
        "kind": "bridge",
        "parameters": "Fix the field, basis, matrices and integer d >= 0 first. Vary q over distinct nonzero points; the degree bound 6d depends only on d.",
        "boundary": "At 6d points a nonzero polynomial of degree 6d can still vanish on the entire sample.",
        "obligations": {"transport": "clear", "return": "roots"}
      }
    }
  ],
  "literature": {"not_needed_reason": "Elementary exponent addition, the polynomial root bound and cancellation of a Laurent unit suffice."}
}
```

The [protocol](protocol.md) checks structure and dependencies, not the implications. Keep unfinished lemmas in the candidate and handoff; record substantive counterexamples as issues via [operations](operations.md). Never attach strategy notes to blind translation packets.
