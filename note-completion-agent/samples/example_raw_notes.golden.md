# Normed Spaces and Completeness

## Normed spaces and the induced metric

A norm abstracts the notion of length on a vector space, and it canonically induces a metric. This section fixes that vocabulary and records the basic inequality that the later completeness arguments rely on.

> [!definition] Normed space
> Let $X$ be a vector space over a field $F \in \{\mathbb{R}, \mathbb{C}\}$. A **norm** on $X$ is a function
> $\lVert \cdot \rVert : X \to \mathbb{R}$ satisfying, for all $x, y \in X$ and all $\alpha \in F$:
>
> (i) $\lVert x \rVert = 0$ if and only if $x = 0$;
> (ii) $\lVert \alpha x \rVert = \lvert \alpha \rvert \, \lVert x \rVert$;
> (iii) $\lVert x + y \rVert \leq \lVert x \rVert + \lVert y \rVert$ (the triangle inequality).
>
> The pair $(X, \lVert \cdot \rVert)$ is called a **normed space**.
>
> ^normed-space

> [!definition] Induced metric
> Let $(X, \lVert \cdot \rVert)$ be a [[#^normed-space|normed space]]. The **metric induced by the norm** is the function
> $d : X \times X \to \mathbb{R}$ defined by
> $$
> d(x, y) \;=\; \lVert x - y \rVert .
> $$
>
> ^norm-induced-metric

> [!theorem] Reverse triangle inequality
> Let $(X, \lVert \cdot \rVert)$ be a [[#^normed-space|normed space]]. For all $x, y \in X$,
> $$
> \bigl\lvert \lVert x \rVert - \lVert y \rVert \bigr\rvert \;\leq\; \lVert x - y \rVert .
> $$
> ^reverse-triangle-inequality

> [!proof] Proof of the reverse triangle inequality
> By the triangle inequality applied to $x = (x - y) + y$,
> $\lVert x \rVert \leq \lVert x - y \rVert + \lVert y \rVert$, hence $\lVert x \rVert - \lVert y \rVert \leq \lVert x - y \rVert$. Interchanging the roles of $x$ and $y$ gives $\lVert y \rVert - \lVert x \rVert \leq \lVert y - x \rVert = \lVert x - y \rVert$. The two inequalities together yield the claim.
> ^reverse-triangle-inequality-proof

> [!remark] The norm is 1-Lipschitz
> [[#^reverse-triangle-inequality|The reverse triangle inequality]] says exactly that the norm is $1$-Lipschitz: for all $x, y \in X$, $\lvert \lVert x \rVert - \lVert y \rVert \rvert \leq \lVert x - y \rVert$. Every Lipschitz map is continuous, so the norm $\lVert \cdot \rVert : X \to \mathbb{R}$ is a continuous function.
> ^norm-is-lipschitz

> [!definition] Banach space
> A **Banach space** is a normed space $(X, \lVert \cdot \rVert)$ that is complete with respect to its [[#^norm-induced-metric|induced metric]]: every Cauchy sequence in $X$ converges to an element of $X$.
> ^banach-space

> [!example] The Euclidean norm on $\mathbb{R}^n$
> On $\mathbb{R}^n$, define $\lVert x \rVert_2 = \left( \sum_{i=1}^n x_i^2 \right)^{1/2}$. This is a norm: it vanishes only at $x = 0$ and is homogeneous, and the triangle inequality is exactly the Cauchy--Schwarz inequality. Its [[#^norm-induced-metric|induced metric]] $d(x, y) = \lVert x - y \rVert_2$ is the usual Euclidean distance, so $(\mathbb{R}^n, \lVert \cdot \rVert_2)$ is a [[#^normed-space|normed space]].
> ^euclidean-norm-example

## Classical examples, the absolute-convergence criterion, and the completion

With the vocabulary in place, this section establishes the completeness of the standard examples, characterizes completeness through absolute convergence, and identifies the completion of an arbitrary normed space.

> [!theorem] Completeness of the finite-dimensional spaces
> For $1 \leq p \leq \infty$, the spaces $\mathbb{R}^n$ and $\mathbb{C}^n$ equipped with the $\ell^p$-norm $\lVert \cdot \rVert_p$ are complete, hence [[#^banach-space|Banach spaces]].
> ^finite-dim-complete

> [!proof] Proof of completeness of the finite-dimensional spaces
> Both $\mathbb{R}$ and $\mathbb{C}$ are complete, and a finite product of complete metric spaces is complete. On a finite-dimensional space all $\ell^p$-norms are equivalent, so Cauchy-ness and convergence are the same for every $p$; hence each $(\mathbb{R}^n, \lVert \cdot \rVert_p)$ and $(\mathbb{C}^n, \lVert \cdot \rVert_p)$ is complete.
> ^finite-dim-complete-proof

> [!theorem] Completeness of $C([0,1])$ under the supremum norm
> Let $C([0,1])$ be the space of continuous functions $f : [0,1] \to \mathbb{R}$ with the supremum norm $\lVert f \rVert_\infty = \sup_{t \in [0,1]} \lvert f(t) \rvert$. Then $C([0,1])$ is complete, hence a [[#^banach-space|Banach space]].
> ^c01-complete

> [!proof] Proof of completeness of $C([0,1])$
> Let $(f_n)$ be a Cauchy sequence in $(C([0,1]), \lVert \cdot \rVert_\infty)$. For each fixed $t \in [0,1]$, the scalar sequence $(f_n(t))$ is Cauchy in $\mathbb{R}$, hence converges; write $f(t) = \lim_n f_n(t)$. Given $\varepsilon > 0$, Cauchy-ness supplies $N$ with $\lVert f_n - f_m \rVert_\infty < \varepsilon$ for $n, m \geq N$; letting $m \to \infty$ gives $\lvert f_n(t) - f(t) \rvert \leq \varepsilon$ for all $t$, so $f_n \to f$ uniformly. A uniform limit of continuous functions on a compact interval is continuous, so $f \in C([0,1])$ and $f_n \to f$ in $\lVert \cdot \rVert_\infty$.
> ^c01-complete-proof

> [!counterexample] $C^1([0,1])$ is not complete under the supremum norm
> The space $C^1([0,1])$ of continuously differentiable functions, equipped with the supremum norm, is **not** complete. For each $n \geq 1$ define $f_n : [0,1] \to \mathbb{R}$ by
> $$
> f_n(x) = \sqrt{\left(x - \tfrac12\right)^2 + \frac{1}{n^2}} .
> $$
> The radicand is a strictly positive polynomial on $[0,1]$, so each $f_n$ is smooth, and in particular $f_n \in C^1([0,1])$. Let $g(x) = \lvert x - \tfrac12 \rvert$. Since $\sqrt{a^2 + \varepsilon^2} \leq \lvert a \rvert + \varepsilon$ for every real $a$ and every $\varepsilon \geq 0$, taking $a = x - \tfrac12$ and $\varepsilon = \tfrac1n$ yields
> $$
> \lVert f_n - g \rVert_\infty \;=\; \sup_{x \in [0,1]} \left\lvert \sqrt{\left(x - \tfrac12\right)^2 + \tfrac{1}{n^2}} - \left\lvert x - \tfrac12 \right\rvert \right\rvert \;\leq\; \frac{1}{n} \xrightarrow[n \to \infty]{} 0 .
> $$
> Hence $(f_n)$ converges uniformly to $g$; in particular $(f_n)$ is a Cauchy sequence in $(C^1([0,1]), \lVert \cdot \rVert_\infty)$. But $g$ is not differentiable at $x = \tfrac12$, so $g \notin C^1([0,1])$. A Cauchy sequence in $C^1([0,1])$ that does not converge within $C^1([0,1])$ witnesses the failure of completeness.
> ^c1-sup-norm-counterexample
> ^c1-not-complete

> [!theorem] Absolute-convergence criterion for Banach spaces
> A normed space $(X, \lVert \cdot \rVert)$ is complete -- hence a [[#^banach-space|Banach space]] -- if and only if every absolutely convergent series in $X$ converges: whenever a series $\sum_{k=1}^{\infty} x_k$ satisfies $\sum_{k=1}^{\infty} \lVert x_k \rVert < \infty$, the series $\sum_k x_k$ converges in $X$.
> ^absolute-convergence-criterion

> [!proof] Proof of the absolute-convergence criterion
> $(\Leftarrow)$ Suppose every absolutely convergent series in $X$ converges, and let $(x_n)$ be a Cauchy sequence in $X$. Passing to a subsequence if necessary, choose indices $n_1 < n_2 < \cdots$ such that $\lVert x_{n_{k+1}} - x_{n_k} \rVert < 2^{-k}$ for every $k \geq 1$. The series $\sum_{k=1}^{\infty} (x_{n_{k+1}} - x_{n_k})$ is then absolutely convergent, since $\sum_k 2^{-k} < \infty$, so by hypothesis it converges in $X$. Its partial sums telescope:
> $$
> \sum_{k=1}^{m} \left( x_{n_{k+1}} - x_{n_k} \right) = x_{n_{m+1}} - x_{n_1} ,
> $$
> so $x_{n_{m+1}}$ converges to some $x \in X$ as $m \to \infty$. Thus the Cauchy sequence $(x_n)$ has a convergent subsequence, and a Cauchy sequence with a convergent subsequence converges to the same limit; hence $(x_n)$ converges in $X$. Therefore $X$ is complete.
> ^criterion-cauchy-tail-bound
>
> $(\Rightarrow)$ Assume $X$ is complete and let $\sum_k x_k$ be absolutely convergent. Write $S_n = \sum_{k=1}^{n} x_k$ for the partial sums. For $m > n$,
> $$
> \lVert S_m - S_n \rVert \;=\; \left\lVert \sum_{k=n+1}^{m} x_k \right\rVert \;\leq\; \sum_{k=n+1}^{m} \lVert x_k \rVert \;\leq\; \sum_{k=n+1}^{\infty} \lVert x_k \rVert ,
> $$
> where the last tail tends to $0$ as $n \to \infty$ because $\sum_k \lVert x_k \rVert$ is a convergent real series. Hence $(S_n)$ is a Cauchy sequence in $X$, and completeness gives $S_n \to S$ for some $S \in X$; that is, $\sum_k x_k$ converges in $X$.
> ^absolute-convergence-criterion-proof

> [!exercise] Completeness failure in the $L^1$-norm
> Show that $C([0,1])$ equipped with the $L^1$-norm
> $$
> \lVert f \rVert_1 \;=\; \int_0^1 \lvert f(t) \rvert \, dt
> $$
> is not a Banach space: exhibit a sequence of continuous functions that is Cauchy with respect to $\lVert \cdot \rVert_1$ but does not converge to a continuous function. (This is the $L^1$-analogue of the failure exhibited for the supremum norm in [[#^c1-not-complete|the preceding counterexample]].)
> ^uniform-convergence-l1-exercise

> [!solution] Solution to the $L^1$-completeness failure
> For $n \geq 2$ define $f_n : [0,1] \to \mathbb{R}$ by
> $$
> f_n(t) \;=\; \begin{cases}
> 0, & 0 \leq t \leq \tfrac12, \\[2pt]
> n\left(t - \tfrac12\right), & \tfrac12 < t < \tfrac12 + \tfrac1n, \\[2pt]
> 1, & \tfrac12 + \tfrac1n \leq t \leq 1 .
> \end{cases}
> $$
> Each $f_n$ is continuous and $0 \leq f_n \leq 1$. For $m \geq n$ the two functions differ only on $\left(\tfrac12, \tfrac12 + \tfrac1m\right)$, where both lie in $[0,1]$, so
> $$
> \lVert f_m - f_n \rVert_1 \;=\; \int_0^1 \lvert f_m - f_n \rvert \, dt \;\leq\; \frac{1}{m} \xrightarrow[m \to \infty]{} 0 ;
> $$
> hence $(f_n)$ is Cauchy in $(C([0,1]), \lVert \cdot \rVert_1)$. Let $g = \mathbf{1}_{(1/2, 1]}$. Then $\lvert f_n - g \rvert \leq 1$ and $f_n \to g$ pointwise except at $t = \tfrac12$, so dominated convergence gives $\lVert f_n - g \rVert_1 \to 0$. If some continuous $h$ satisfied $f_n \to h$ in $\lVert \cdot \rVert_1$, then a subsequence of $(f_n)$ would converge to $h$ almost everywhere, forcing $h = g$ almost everywhere; but no continuous function equals the step $g$ almost everywhere, since $g$ is discontinuous at $\tfrac12$. Thus the Cauchy sequence $(f_n)$ has no limit in $C([0,1])$, and $(C([0,1]), \lVert \cdot \rVert_1)$ is not complete.
> ^uniform-convergence-l1-solution

> [!remark] Completion of a normed space
> Every normed space $(X, \lVert \cdot \rVert)$ embeds isometrically as a dense subspace of a Banach space $(\widehat{X}, \lVert \cdot \rVert_{\widehat{X}})$: take the metric completion [[metric-spaces#^metric-completion|constructed for metric spaces in the preceding chapter]] and note that the vector operations and the norm extend continuously to the completion. The pair $(\widehat{X}, \iota)$ is called the **completion** of $X$, where $\iota : X \hookrightarrow \widehat{X}$ is the isometric embedding.
>
> The completion is unique up to a unique isometric isomorphism: if $X$ embeds isometrically with dense image into a Banach space $Y$, then there is a unique isometric isomorphism $T : \widehat{X} \to Y$ with $T \circ \iota = j$, where $j : X \hookrightarrow Y$ is the second embedding.
>
> ```latex
> % figure: completion-unique-iso
> \begin{tikzcd}[row sep=large, column sep=large]
> & \widehat{X} \arrow[dr, dashed, "\exists!\, T"] & \\
> X \arrow[ur, "\iota"'] \arrow[rr, "j"'] & & Y
> \end{tikzcd}
> ```
> ^completion-uniqueness
