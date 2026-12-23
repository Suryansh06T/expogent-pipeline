Lecture 7 — Normed spaces and completeness   (cont. from Lecture 6, metric spaces)

1. def normed space: X v.s. / F. norm ||·|| : X → ℝ s.t. (i) ||x|| = 0 ⟺ x = 0;
(ii) ||αx|| = |α|·||x||; (iii) Δ-ineq ||x+y|| ≤ ||x||+||y||. call (X, ||·||).

2. def induced metric: d(x,y) := ||x−y|| ⇒ every normed space is a metric
space; convergence/Cauchy in the normed space = convergence/Cauchy w.r.t. d.

3. thm reverse triangle ineq: | ||x|| − ||y|| | ≤ ||x−y||.
Proof (in class): ||x|| = ||(x−y)+y|| ≤ ||x−y|| + ||y|| ⇒ ||x||−||y|| ≤ ||x−y||,
swap x,y. so the norm is 1-Lipschitz, hence continuous.

4. def Banach space = complete normed space (every Cauchy seq converges in X).

5. examples. (a) ℝⁿ, ℂⁿ w/ ||·||_p, 1≤p≤∞ complete. (b) C([0,1]) w/ ||·||_∞
complete — uniform limit of continuous fns is continuous. (c) C¹([0,1]) w/
||·||_∞ is NOT complete. ~~f_n(x) = sqrt((x−1/2)² + 1/n²)~~ ... wait that
actually works? [illegible: "check the convergence + that limit ∉ C¹"] limit is
|x−1/2| ∉ C¹; f_n smooth; uniform?  then notes stop mid-sentence.

6. boxed: thm. A normed space X is Banach ⟺ every absolutely convergent series
Σx_n in X (meaning Σ||x_n|| < ∞) converges in X. pf: (⇐) take Cauchy (x_n);
pick subseq with ||x_{k+1}−x_k|| ≤ 2^{−k}; write as telescoping abs-conv series
... then partial sums → limit by hyp., get conv of orig seq. (⇒) tails of an
abs-conv series are Cauchy — justify via item 3. boxed result.

7. HW2 #3 (relates to item 5c): show C([0,1]) w/ the L¹-norm ||f||₁ := ∫₀¹|f|
is NOT complete; exhibit a Cauchy sequence that fails to converge.

8. rem + [diagram: hand-drawn triangle] completion. Every normed space X
embeds isometrically as a dense subspace of a Banach space X̂ (exists by the
metric completion from Lecture 6). Diagram: X at bottom-left, X̂ top, Y
bottom-right (Y a Banach space, X ↪ Y isometric dense); dashed arrow X̂ → Y
"unique iso". If X ↪ X̂ and X ↪ Y both isometric with dense image, then there's
a unique isometric isomorphism X̂ ≅ Y making the triangle commute.
