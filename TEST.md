# Textbook Galaxy prerequisite test

## Question

Does one whole-set Savant request yield more verified, meaningful cross-book prerequisites than a 400,000-token pipeline that links from compact concept lists?

## Method

Both methods saw the same seven OpenStax books as text. Each section has a stable identifier from its source module or PDF bookmark, and a chapter identifier from the source hierarchy. The XML conversion removed images and linearized MathML. The PDF conversion retained the text layer, including its original limitations in formula layout. The selected editions have an explicit CC BY 4.0 notice. Adding Precalculus would put the local estimate above the whole-request context limit.

- **A** sent all seven books together once. The request asked for directed links in which a passage in one book uses a prerequisite that a passage in a different book defines or teaches.
- **B** produced concept lists with verbatim passages from single-book requests. Large books were split at section boundaries so each request fit the token budget. A merge request received only those lists and used the same link instruction and completion budget as A. Both methods requested up to 210 links with the best-supported links first.
- A link verified when the two section IDs existed in different books and both nonempty quotes matched contiguous substrings within their cited sections. Verification changed only whitespace. Counts deduplicate directed pairs by section IDs and concept names after case and punctuation normalization. The comparison also checks the overlap of directed section pairs to show how much wording choices affect the result.
- The manual audit draws up to 20 A-only links uniformly using seed 42. A link counts as meaningful when Y is genuinely useful for understanding how X works and the passages establish both the actual use of Y and what Y means.

## Results

**Gate failed.** The whole-set method found 16 quote-verified cross-book links, 0.14× the baseline's 111. The gate called for about 1.5× as many, with most A-only links judged meaningful. Work stopped in Phase 0.

| Measure | A · whole set | B · compacted lists |
| --- | ---: | ---: |
| Prompt tokens in final link request, as reported by the API | 3,418,381 | 154,605 |
| Completion tokens in final link request, including reasoning | 26,546 | 90,992 |
| Candidate links returned | 32 | 193 |
| Quote-verified distinct links | 16 | 111 |
| Share verified | 50.0% | 57.5% |
| Distinct directed section pairs verified | 15 | 104 |
| Verified links unique to the method by section and concept | 16 | 111 |

Exact concept-and-section overlap was 0. Directed section-pair overlap was 2. A rejected 16 candidates for quote mismatches. B rejected 76 for quote mismatches, 5 for unknown section IDs, and 1 for citing the same book. Both quotes for all 111 verified B links also appear in the supplied concept lists.

B used 16 single-book list requests before merging. The list requests reported 3,425,867 prompt tokens in total and yielded 2,737 parseable rows. The largest B input was 288,372 tokens. The largest B request including its completion was 325,719 tokens. The reported A and B runs used low reasoning effort and the same 120,000-token completion cap for link generation. Preliminary attempts that were rate-limited or used smaller completion budgets are preserved separately in the cache.

## Audit of A-only links

All 16 available links were reviewed. Eight passed the semantic audit. Each row names the application first and its proposed prerequisite second.

| Application → prerequisite | Meaningful | Assessment |
| --- | --- | --- |
| Combining forces → vector addition | Yes | The physics passage explicitly applies vector addition to forces. The calculus passage teaches the construction. |
| de Broglie's explanation → standing waves | Yes | The explanation uses a standing wave to account for quantization. The physics passage describes the defining behavior of such a wave. |
| Low-speed limit of relativistic kinetic energy → binomial series | Yes | The physics passage explicitly uses the expansion in the limiting argument. The calculus passage identifies the series being used. |
| Rotational variables → polar coordinates | No | A description of angular position establishes the use of an angle. It gives no evidence that the full polar coordinate representation is required. |
| Radioactive decay → first-order integrated rate law | No | Both use the same differential-equation structure. The chemistry topic is a parallel application, and the quoted decay passage does not identify a chemical rate law it depends on. |
| Ionic bonding in sodium → first ionization energy | Yes | Removing the first electron from sodium is a step in the energy calculation. The chemistry passage defines the quantity for that step. |
| Instantaneous velocity → derivative at a point | No | The application is real. The proposed defining quote stops before the definition. |
| pH → logarithmic function | No | The dependency is real. The supplied use quote stops before the formula and does not show a logarithm. |
| Phase changes → vapor pressure | No | Both passages define vapor pressure at equilibrium. The pair does not establish a separate prerequisite link. |
| Chlorine in ionic bonding → electron affinity | No | The energy figure is consistent with electron affinity. The quoted application refers to “this process” without identifying electron attachment. |
| Magnetic field via force on a charge → cross product | Yes | The physics passage explicitly uses the operation. The calculus passage explains its orthogonality property. |
| Activity calculation → mole and Avogadro's number | Yes | The physics passage uses the particles-per-mole conversion. The chemistry passage defines the unit behind it. |
| Viscosity → intermolecular forces | No | The physics quote defines viscosity through fluid friction. It does not show intermolecular forces being used to explain the viscosity. |
| Kepler's first law → ellipse | Yes | The law depends on the ellipse and the role of a focus. The calculus passage defines the curve through its two foci. |
| Electric flux through a flat surface → dot product | Yes | The physics passage explicitly takes a scalar product. The calculus passage identifies the dot product and its scalar result. |
| Transverse wave velocity → derivatives of sine and cosine | No | The physics passage calls for a partial derivative in time. It does not identify a sine or cosine being differentiated. |

## Five verified examples from A

1. **Combining forces → vector addition.** University Physics Volume 1, Forces, `m58295`, adds forces as vectors. Calculus Volume 3, Vectors in the Plane, `b010`, gives the tip-to-tail construction for adding two vectors.
2. **de Broglie's explanation → standing waves.** Chemistry 2e, Development of Quantum Theory, `m68733`, uses a circular standing wave to explain quantization. University Physics Volume 1, Standing Waves and Resonance, `m58373`, explains the behavior of a standing wave.
3. **Relativistic kinetic energy at low speeds → binomial series.** University Physics Volume 3, Relativistic Energy, `m58572`, uses the binomial expansion to recover the classical energy limit. Calculus Volume 2, Working with Taylor Series, `b050`, identifies the expansion as a Maclaurin series.
4. **Magnetic force on a moving charge → cross product.** University Physics Volume 2, Magnetic Fields and Lines, `m58739`, uses the velocity–field cross product. Calculus Volume 3, The Cross Product, `b013`, explains the vector operation.
5. **Kepler's first law → ellipse.** University Physics Volume 1, Kepler's Laws of Planetary Motion, `m58350`, locates the Sun at a focus of an elliptical orbit. Calculus Volume 2, Conic Sections, `b057`, defines an ellipse using both foci.

The exact passage pairs are in the score cache under `verified_A`.

## Source editions and attribution

The source text and passages in the cache and this report come from OpenStax and its content contributors. They are licensed under [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/). This experiment reformats book text as plain text and omits images. The contributors are credited in the source editions.

| OpenStax title | Attribution to retain | Pinned source |
| --- | --- | --- |
| Calculus Volume 1 | Download for free at http://cnx.org/content/col11964/latest/. | [OpenStax PDF](https://d3bxy9euw4e147.cloudfront.net/oscms-qa/media/documents/Calculus_Volume_1-OP.pdf) |
| Calculus Volume 2 | Download for free at http://cnx.org/content/col11965/latest/. | [OpenStax PDF](https://d3bxy9euw4e147.cloudfront.net/oscms-qa/media/documents/Calculus_Volume_2-OP.pdf) |
| Calculus Volume 3 | Download for free at http://cnx.org/content/col11966/latest/. | [OpenStax PDF](https://d3bxy9euw4e147.cloudfront.net/oscms-qa/media/documents/Calculus_Voume_3-LR.pdf) |
| Chemistry 2e | Access for free at openstax.org. | [OpenStax source](https://github.com/openstax/osbooks-chemistry-bundle/blob/975a49c31da3695a011455c975c53135438350d1/collections/chemistry-2e.collection.xml) · [Book](https://openstax.org/details/books/chemistry-2e) |
| University Physics Volume 1 | Access for free at openstax.org. | [OpenStax source](https://github.com/openstax/osbooks-university-physics-bundle/blob/650d22eea7eed6c35fc0408d8f3db621748165e0/collections/university-physics-volume-1.collection.xml) · [Book](https://openstax.org/details/books/university-physics-volume-1) |
| University Physics Volume 2 | Access for free at openstax.org. | [OpenStax source](https://github.com/openstax/osbooks-university-physics-bundle/blob/650d22eea7eed6c35fc0408d8f3db621748165e0/collections/university-physics-volume-2.collection.xml) · [Book](https://openstax.org/details/books/university-physics-volume-2) |
| University Physics Volume 3 | Access for free at openstax.org. | [OpenStax source](https://github.com/openstax/osbooks-university-physics-bundle/blob/650d22eea7eed6c35fc0408d8f3db621748165e0/collections/university-physics-volume-3.collection.xml) · [Book](https://openstax.org/details/books/university-physics-volume-3) |

## Reproduce

Run the scoring command from the project directory. It reads the compressed corpus and raw responses from the cache.

~~~text
python phase0.py score
~~~

## Limits

The experiment compares one whole-set run with one particular compaction pipeline. A returned 32 candidates while using 26,546 of its 120,000 completion tokens. The result measures which links each run surfaced, with no exhaustive inventory of all possible links. A quote match establishes provenance. The manual audit checks whether the A-only passages establish the actual prerequisite relationship. B was scored for provenance and its links received no separate semantic audit. Section-pair overlap can group distinct concepts from the same two sections, while concept-pair overlap can miss synonyms. PDF text extraction can flatten superscripts and fraction layout. An exact match refers to the saved text representation.
