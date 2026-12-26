# AI usage disclosure

Generative AI was used in developing `eventus`. The tool was Claude
(Anthropic), used as a coding and editing assistant for source code, tests,
and documentation. Claude Opus 5.x and Fable 5.x models were used throughout.

## What is the author's

The author made the architectural, design, and statistical decisions. The
object-oriented design, the inheritance hierarchies, and the use of
configuration files are the author's ideas.

The author's decisions include, but are not limited to:

1. **The abstractions.** Events, episodes, and observation periods become
   abstractions. The inheritance rules are carefully designed so that code is
   not repeated (DRY). Different concepts get different abstractions and
   inheritance, and are organized in subfolders with READMEs that explain the
   object-oriented design.
2. **Design by contract.** An object is validated once, when it is made, and
   does not need to be checked again.
3. **An algebra of objects.** Objects are made from other objects and combined
   with each other. For example, observation periods can be made from
   episodes, and observation periods, episodes, and events combine into a
   `CohortTimeline`.
4. **Intermediate objects.** Results are validated objects too, so one
   analysis can feed another, and plots do not need to check their data.
5. **Configuration files as an abstraction.** What to do is declared in a
   file, apart from the code that does it.
6. **Declarative cleaners and reports.** Cleaning rules are declared before
   they are applied, and a report records what each rule did. This makes the
   work transparent, archivable, and reproducible. Each kind of cleaning step
   is its own class, with a common parent, so a step can hold details of its
   own. The report is then a pipeline that can be drawn, with each step as a
   box.
7. **Visualization.** Plots are made from intermediate objects, taking
   advantage of design by contract.

The README in each folder of `src/eventus/` explains these designs in more
detail.

## How the AI assisted

- **Code.** The author wrote some classes, which the AI then edited or
  refactored. For the others, the author specified the design (attributes,
  methods, helper methods, and constructors) and the AI implemented it to
  that specification. The author checked the files and approved them to the
  best of his ability. The AI was very helpful in running consistency checks
  across the package before releases.
- **Tests.** This is where the AI was used most heavily. The AI wrote most of
  the test code at the author's direction.
- **Documentation.** In some cases the author wrote a draft and the AI edited
  it. In others the author gave the content as bullet points and the AI wrote
  it up. In others the AI wrote a first draft at the author's direction and
  the author revised it. The AI also helped locate and format references,
  check quotations against the source papers, and check arithmetic. It was
  also very helpful in checking grammar, spelling, and readability.
- **Working documents.** The AI helped maintain the project's intermediate
  documents: to-do lists, plans listing which classes and files a fix touched
  (especially when one design change, error, or improvement reached across
  many files), and a literature review built up one reference at a time as
  the author obtained the papers. Each literature entry records what the
  paper says, with quotations checked against the source.
- **Consistency and release work.** The AI drafted CHANGELOG entries and
  checked docstrings and READMEs against the changelog and the code, flagging
  stale text and dead code for the author to decide on. It is used to run the
  documented examples and confirm the quoted numbers. During development some
  examples break, and the AI helps keep track of which ones are expected to.
  It checked citations against the source papers and, after each push,
  confirmed the repository matched the reviewed files.
- **Renaming.** The AI was super helpful when a concept got a better name, for
  example, `ObsPeriod` becoming `AnalysisPeriod`. It kept track of every
  mention in the code, tests, docstrings, and READMEs.
- **Figures.** The AI was also super helpful in making figures, such as the
  ones in `figures/`. The author decided what to show, and the AI wrote the
  scripts that draw them.

## Human oversight

The rule was that every change was proposed first and made only after the
author approved it. The author reviewed the changes, often sent them back
with corrections, and made every commit himself. As in any software, errors
may remain; reports are welcome.

The human review was critical. The AI sometimes made errors. Examples are:

- rewriting attributes, methods, and documentation styles without the
  author's approval. This usually happened during bigger modifications, for
  example, removing error chaining after one class was refactored into
  several.
