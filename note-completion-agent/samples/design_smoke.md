# Design Smoke Test

> [!prereq] Prerequisites
> Comfort with vectors, matrices, and basic calculus.

## Numbered boxes, links, and tagged equations

This section exercises every box style: a definition, a theorem with its own separate proof, a worked example, and a tagged display equation.

> [!definition] The exponential map
> For a matrix $A$, define
> $$e^{A} = \sum_{k=0}^{\infty} \frac{A^k}{k!}.$$
> ^exp-map

> [!theorem] Norm preservation
> If $A^{T} = -A$ then $e^{A}$ is orthogonal, as noted in [[#^exp-map|the definition of the exponential map]].
> ^norm-preservation

> [!proof] Proof of norm preservation
> Let $A$ be skew-symmetric and set $R(\theta) = e^{\theta A}$. Then
> $$\frac{d}{d\theta}\bigl(R^{T}R\bigr) = 0, \qquad R(0)^{T}R(0) = \mathbb 1.$$
> Hence $R^{T}R = \mathbb 1$ for all $\theta$.
> ^norm-preservation-proof

> [!example] A rotation generator
> The matrix
> $$J = \begin{pmatrix} 0 & 1 \\ -1 & 0 \end{pmatrix}$$
> is skew-symmetric, so [[#^norm-preservation|the theorem]] applies and $e^{\theta J}$ is orthogonal for every $\theta$.
> ^rotation-generator

> [!remark] Tagged equations
> A tagged display equation carries a label for later reference:
> $$J = \begin{pmatrix} 0 & 1 \\ -1 & 0 \end{pmatrix}. \tag{J}$$
> ^tagged-equation

> [!lookahead] Looking ahead
> The same construction reappears for the rotation group in three dimensions.
