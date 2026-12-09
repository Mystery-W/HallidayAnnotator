# HallidayAnnotator

**English** · [简体中文](README.zh-CN.md)

Explore how the same words do different jobs in English discourse. The local workbench aligns Halliday and Matthiessen’s systemic functional grammar with the words of a text or dialogue. A separate Martin and White appraisal layer tracks attitude, engagement and graduation. Select a word or annotation to inspect its source span, evidence and status.

[Quick start](#quick-start) · [Read an example](#read-an-example) · [Command line and Python](#command-line-and-python) · [Research evidence](#research-evidence)

![The English workbench aligns the judgement expressed by “fool” with its target “you” and the stance marker “argue”.](docs/images/workbench-en.png)

## Quick start

Use **Python 3.10+** with **spaCy 3.8.x**. The repository includes the English model `en_core_web_sm 3.8.0`, lexical resources and 43 original example texts. From an Anaconda Prompt or PowerShell window:

```powershell
git clone https://github.com/Mystery-W/HallidayAnnotator.git
cd HallidayAnnotator
conda activate NLP
python -c "import spacy; print(spacy.__version__)"
python webapp.py --open
```

Replace `NLP` with your compatible environment. To create a dedicated environment, run `conda env create -f environment.yml`, then `conda activate halliday-ifg`. On a configured Windows machine you can also double-click **启动标注工作台.cmd** in the repository root. The default port is `8769`; pass `--port` to select another.

1. Paste English text or load **Appraisal and cross-paragraph quotation**. In a dialogue, begin each turn on its own line with a speaker label such as `Editor:`.
2. Open **Analysis settings**, choose the systems to include and select **Run analysis**. Each column in the score represents a word. Start with **By analytical function** to read the rows.
3. Select a band to inspect its evidence. Use the sentence selector to see the surrounding discourse. **Export JSON** saves the analysis. The system network links annotations to definitions, diagnostic criteria and book references.

The workbench, system-network reader and example trees open in English on a first visit. Use the **English / 简体中文** selector to change the display language. Both views analyse English source text. English explanatory prose in the knowledge base was translated with local model assistance. For close readings, switch to the Chinese wording and consult the cited edition. Both display languages are bundled for offline use.

## Read an example

> I argue that you are a fool.

| Wording | Analytical question | Default appraisal reading |
|---|---|---|
| *I argue* | Who takes responsibility for the claim, and how? | *argue* is a candidate for **engagement → pronounce**. The source is *I*. The following clause supplies the proposition. |
| *a fool* | Who is evaluated, and in what respect? | *fool* expresses a negative judgement of *you* along the dimension of **capacity**. |

Change the opening to *She argues that…* and the engagement layer attributes the proposition to an external voice. In *You aren't a fool*, it retains the negative lexical reading of *fool* and records the denial. Version **0.5.0rc3** includes 135 attitude noun lemmas and profiles 62 stance verbs in their grammatical contexts. [Vocabulary](halliday/appraisal_vocabulary.py) · [Appraisal network and output fields (Chinese)](docs/appraisal/network.md)

## What the workbench annotates

| Unit | What to inspect | Where to look in the output |
|---|---|---|
| Text, passage and turn | Speaker, cohesive markers, lexical chains, quotations spanning sentences, changes in evaluation | `passages`, `lexical_chains`, `relations`, `appraisal` |
| Clause complex and clause | Taxis, expansion, projection, embedding, non-finite clauses and verbal group complexes | `clause_complexes`, `units`, `verbal_complexes` |
| Parallel clause analyses | Processes, participants and circumstances; ergative roles; mood, modality and polarity; Theme and information | `units[].annotations`, `units[].checks` |
| Groups, phrases and words | Internal structure, lemmas, part of speech, morphology and dependencies | `groups` and `tokens` in each clause |
| Appraisal | Attitude, engagement and graduation, including identifiable sources and targets | `appraisal.mentions`, `resources`, `changes`, `contrasts` under `appraisal` |

**Counting clauses.** Written sentences provide navigation. The summary reports candidate clauses, ranking verbal clauses and embedded clauses separately. *We are allowed to extend the licence* is analysed as one clause. In *We stopped to rest*, *to rest* contributes a dependent clause of purpose. Source intervals use zero-based, half-open Python character offsets. Discontinuous units can carry several `segments`.

**Reading evidence.** `observed` identifies a recoverable form or supplied observation, `inferred` a structural inference, and `candidate` a reading for review. Actual intonation, prominence and tonicity require independent prosodic evidence. Text-only analysis can optionally look up CMUdict pronunciations.

The knowledge base groups 585 project codes into 19 families. Browse the networks, search codes and locate figures and tables by chapter. Open `workbench/framework.html` in a browser for offline reading, or attach your own fourth-edition PDF for page previews. [Book-to-software map](docs/book_map.csv) · [Module assignments (Chinese)](docs/IFG4模块归属复核.md)

## Command line and Python

Run these commands from the repository root to reproduce settings, process longer texts or export XML:

```powershell
python -m halliday annotate --input ".\samples\appraisal_projection.txt" --output ".\results\projection.json"
python -m halliday annotate --input ".\examples\02_valve_lesson.txt" --format xml --output ".\results\lesson.xml"
python -m halliday batch --input ".\examples" --profiles ".\profiles" --output ".\results\corpus"
python -m halliday catalogue --code D-021
```

Batch mode recursively reads UTF-8 files, mirrors the input directory structure and reports successes and failures. Use `--overwrite` to replace existing outputs. Running from the checkout uses the bundled model; library installations can set `model` to a model directory.

```python
from halliday import annotate


def main() -> None:
    """Print each attitude expression, its target, classification and lexical polarity."""
    doc = annotate("You are a fool.")
    for item in doc["appraisal"]["mentions"]:
        target = item.get("target") or {}
        print(item["expression"], target.get("text"), item["feature"], item["base_polarity"])


if __name__ == "__main__":
    main()
```

Expected output: `fool You capacity negative`. The workbench, CLI and Python API use the same annotation engine.

<details>
<summary><strong>Custom dictionaries, context and human review</strong></summary>

To treat *modular* as positive appreciation of value in a particular domain, paste the following configuration into the workbench or save it as a UTF-8 JSON file and pass it to `--config`.

```json
{
  "appraisal_lexicon": {
    "modular": {"pos": "ADJ", "type": "appreciation", "subtype": "valuation", "polarity": "positive"}
  }
}
```

| Adjust | Settings |
|---|---|
| Systems, appraisal branches and evidence status | `systems`, `appraisal_systems`, `statuses` |
| Domain verbs, attitude vocabulary and token patterns | `process_lexicon`, `appraisal_lexicon`, `token_rules` |
| Lexical relations and discourse search windows | `lexical_relations`, `cohesion_window`, `appraisal_window` |
| Speaker labels, known register and prosodic observations | `speaker_labels`, `register`, `prosody` |
| Human review and binding a record to its source | `review`, `appraisal_review`, `source_sha256` |

In batch mode, a matching JSON file under `profiles/` supplies text-specific information. [Domain configuration example](configs/domain_dictionary.json) · [Appraisal review format (Chinese)](docs/appraisal/network.md)

</details>

## Research evidence

The code inventory describes theoretical coverage. Regression tests check specified behaviours. Corpus evaluations measure performance against a particular reference and scoring rule. Ambiguous senses, unusual inflections, free indirect discourse and invoked evaluation often need human review.

| Question | Materials |
|---|---|
| Where has a code been observed? | [Coverage by code](docs/code_coverage.csv) · [Original text index](docs/example_index.csv) · [Sampling criteria](docs/原创语篇准确性抽查/核对说明.md) |
| How well are evaluation, targets, negation and changes detected? | [Held-out appraisal study](docs/appraisal/README.md) · [Literal appraisal and external review data](docs/appraisal/experiment-03/README.md) |
| How well are explicit cohesive markers and their arguments recovered? | [Three-way comparison and GDTB evaluation](docs/cohesion/04/README.md) · [Inventory and examples](docs/cohesion/04/inventory.csv) |
| What errors occur in Theme, Vocative and transitivity analyses? | [Theme boundaries](docs/external_validation.md) · [Vocatives in dialogue](docs/呼语识别与对话检验.md) · [Experiential roles](docs/experiential_lexicon.md) |

The study reports are in Chinese and specify their versions, corpora and scoring units. For example, release 0.3.0rc1 achieved **22.22% exact-match F1** for target span plus polarity in 600 external laptop-review sentences. The project has no single accuracy estimate for full annotation of arbitrary discourse. Run `python -m unittest discover -s tests -q` to check the current regression suite. [Validation overview](docs/验证说明.md)

## Theory and resources

- Halliday and Matthiessen, *Halliday’s Introduction to Functional Grammar* (4th ed., 2014), provides the grammatical framework. The project supplies operational criteria and evidence-linked annotations. [Publisher](https://doi.org/10.4324/9780203431269)
- Martin and White, *The Language of Evaluation* (2005), provides the appraisal framework. The same wording can receive a discourse-semantic analysis and an IFG lexicogrammatical analysis. [Publisher](https://doi.org/10.1057/9780230511910)
- Language resources include the bundled spaCy model, WordNet-derived resources, CMUdict and an attitude adjective lexicon. [Sources and distribution](docs/来源与分发.md) · [Appraisal lexicon provenance](docs/appraisal/README.md)
