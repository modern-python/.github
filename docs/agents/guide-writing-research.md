# Integration guide writing research

## Structure and pacing

- A tutorial builds a coherent learning experience around an achievable task. Provide feedback early and repeatedly, minimize choices, and defer generalized explanation until the learner has encountered the concept. [Diátaxis tutorials](https://diataxis.fr/tutorials/).
- GitHub's quickstart model defines the audience, prerequisites, and deliverable up front, puts runnable commands near the beginning, and directs readers to reference material after the task. Its approximately 600-word target applies to quickstarts, not more complex tutorials. [GitHub quickstart content model](https://docs.github.com/en/contributing/style-guide-and-content-model/quickstart-content-type).
- For this guide, organize the tutorial around two observable outcomes: an order persists with its event, then redelivery leaves one corresponding consumer effect. Show the transaction boundaries immediately, explain each operation beside its relevant code, and move advanced broker configuration into follow-up material.

## Readable, useful examples

- Make the sample short, correct, idiomatic, and runnable, documenting its prerequisites, dependencies and expected result. The sample should teach the feature even if the rest of the application setup is available separately. Test the sample and maintain it like production code. [Google technical writing on sample code](https://developers.google.com/tech-writing/two/sample-code).
- Use progressively more involved examples, descriptive domain names and comments only where the reasoning is otherwise unclear. Avoid distracting implementation detail or abbreviations that leave the learner guessing. [Google technical writing on sample code](https://developers.google.com/tech-writing/two/sample-code).
- For transactional messaging, use one realistic domain event with a stable ID. Present the producer and consumer transaction snippets separately, and offer a single runnable sample for setup and verification. A duplicate needs to retain the same event ID and demonstrate a real domain effect.

## Presentation

- Use descriptive sentence-case headings, short paragraphs, left-aligned text, meaningful links, and semantic heading hierarchy. Preserve equivalent text for diagrams, make color secondary to labels, and use tables only where they improve comparison. [Google accessible documentation](https://developers.google.com/style/accessibility).
- A labeled transaction-flow diagram is a better teaching aid here than a generic illustration. Distinguish the producer commit, delivery, consumer commit, acknowledgement, and potential redelivery through labels and boundaries. Use a compact failure comparison only where ordering matters.
- Zensical offers syntax-specific code blocks, file titles, line highlighting and copying. Use a file title whenever code is meant to be saved in a named file and highlight selected transaction statements only if that helps comprehension. [Zensical code blocks](https://zensical.org/docs/authoring/code-blocks/).
- An admonition can isolate relevant exceptions or cautions without interrupting the main procedure. Avoid stacking multiple callouts or using them for ordinary prose. [Zensical admonitions](https://zensical.org/docs/authoring/admonitions/).
- Use the existing site's theme and palette. Confirm rendered snippets, navigation, responsive width and contrast in both themes. [Google accessible documentation](https://developers.google.com/style/accessibility).

## Editorial approach

Apply the humanizer skill as a final prose edit. Prefer direct statements and concrete effects to ornamental language, repeated conclusions, staged transitions or redundant bullets. Reserve technical terminology for concepts that carry meaning in the code and delivery guarantees.
