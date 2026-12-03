# Algorithme de Consensus & Polarisation — POLARIS

Ce document détaille les formules mathématiques implémentées dans `backend/app/services/consensus_service.py`.

---

## 1. Score de Consensus

### Formule
1. Normalisation de chaque vote valide $v_i \in [\text{min}, \text{max}]$ sur $[0, 1]$ :
   $$u_i = \frac{v_i - \text{scale\_min}}{\text{scale\_max} - \text{scale\_min}}$$
2. Écart-type de population :
   $$\sigma_u = \sqrt{\frac{1}{n} \sum_{i=1}^{n} (u_i - \bar{u})^2}$$
3. Score de consensus sur $[0, 100]$ :
   $$\text{Score} = \text{clamp}\big(100 \times (1 - 2 \sigma_u),\; 0,\; 100\big)$$

### Classification
- **$\text{Score} \ge 75$** : Bon consensus (`high`)
- **$50 \le \text{Score} < 75$** : Consensus modéré (`moderate`)
- **$\text{Score} < 50$** : Faible consensus (`low`)

### Pourquoi ça fonctionne
Sur $[0, 1]$, la dispersion minimale est $\sigma_u = 0$ (tous les votes identiques $\Rightarrow \text{Score} = 100$). La dispersion maximale théorique est atteinte lorsque 50% votent $0$ et 50% votent $1$, ce qui donne $\sigma_u = 0.5 \Rightarrow \text{Score} = 0$.

---

## 2. Indicateur de Polarisation Bimodale

Pour distinguer une simple dispersion uniforme d'une véritable **polarisation en deux camps**, Polaris applique deux conditions conjointes dès que $n \ge 30$ :
1. **Coefficient de bimodalité de Sarle** :
   $$BC = \frac{\gamma_1^2 + 1}{\kappa + \frac{3(n-1)^2}{(n-2)(n-3)}} > 0.555$$
   (où $\gamma_1$ est l'asymétrie et $\kappa$ l'excès de kurtosis).
2. **Séparation en deux pôles** :
   - Part à gauche ($< \text{milieu}$) $\ge 25\%$
   - Part à droite ($> \text{milieu}$) $\ge 25\%$
   - Part au centre ($= \text{milieu}$) $\le 30\%$

### Limites
- L'indicateur reste en statut `insufficient_data` pour $n < 30$.
- Il s'agit d'un indicateur statistique descriptif, non d'une preuve causale d'intention de groupe.

---

## 3. Trois Exemples Numériques

### Exemple 1 : Bon consensus (`high`)
- Valeurs sur $[0, 100]$ : `[78, 80, 82, 79, 81]`
- Normalisées : `[0.78, 0.80, 0.82, 0.79, 0.81]`, $\bar{u} = 0.80$
- $\sigma_u = \sqrt{0.0002} \approx 0.01414$
- $\text{Score} = 100 \times (1 - 2 \times 0.01414) \approx \mathbf{97.17}$ $\Rightarrow$ **Bon consensus (`high`)**.

### Exemple 2 : Consensus modéré (`moderate`)
- Valeurs sur $[0, 100]$ : `[40, 50, 60, 70, 80]`
- Normalisées : `[0.4, 0.5, 0.6, 0.7, 0.8]`, $\bar{u} = 0.60$
- $\sigma_u = \sqrt{0.02} \approx 0.14142$
- $\text{Score} = 100 \times (1 - 2 \times 0.14142) \approx \mathbf{71.72}$ $\Rightarrow$ **Consensus modéré (`moderate`)**.

### Exemple 3 : Polarisation maximale (`low`)
- Valeurs sur $[0, 100]$ : 25 votes à `10` et 25 votes à `90` ($n = 50$)
- Normalisées : `0.10` et `0.90`, $\bar{u} = 0.50$
- $\sigma_u = 0.40$
- $\text{Score} = 100 \times (1 - 2 \times 0.40) = \mathbf{20.00}$ $\Rightarrow$ **Faible consensus (`low`)**.
- Comme $n = 50 \ge 30$, $BC > 0.555$, gauche = $50\% \ge 25\%$, droite = $50\% \ge 25\%$, centre = $0\% \le 30\%$, l'indicateur signale `polarized_indication`.
