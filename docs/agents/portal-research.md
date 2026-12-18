# Documentation portal research

## Entry point

- Give readers a short route to their first working service and a separate route to find a library. GitHub's [get started content model](https://docs.github.com/en/contributing/style-guide-and-content-model/get-started-content-type) limits introductory material to the essentials. The [Kubernetes documentation](https://kubernetes.io/docs/home/) is an example of a portal that exposes distinct starting, conceptual, task and reference sections.
- Use meaningful, descriptive headings and links, with the most relevant information first. This follows the [GitHub Docs writing guide](https://docs.github.com/en/contributing/writing-for-github-docs/best-practices-for-github-docs) and [Microsoft's guidance on documentation links](https://learn.microsoft.com/en-us/contribute/content/how-to-write-links).

## Getting started

- Give experienced Python developers a focused task, state what they will run and list the prerequisites. Put the first runnable command near the beginning, provide the essential steps, and get to an observable working result early. Follow with links for deeper learning. See GitHub's [quickstart content model](https://docs.github.com/en/contributing/style-guide-and-content-model/quickstart-content-type).
- Write commands in execution order, explain values that must be replaced, and describe expected results when they help readers check their progress. If templates have distinct procedures, use distinct sections. Link to the project's existing procedures where possible to avoid maintaining copies. See Google's [procedure guidelines](https://developers.google.com/style/procedures).
- Keep the first working experience practical and achievable. Reserve detailed conceptual explanations and API reference for the relevant project's documentation. See [Diátaxis](https://diataxis.fr/start-here/) and its guidance on [tutorials](https://diataxis.fr/tutorials/).

## Project catalog

- Provide one browsable entry per project, grouped by the problem it solves. Use the same fields for each entry: project name, short description, documentation and source link. Backstage's [software catalog](https://backstage.io/docs/features/software-catalog/) illustrates centralized discovery backed by metadata maintained in source control.
- Use project-owned documentation to verify descriptions and link destinations, using repository documentation where a standalone site does not exist. Keep framework integrations discoverable through the modern-di documentation, consistent with the site's existing integration policy.
- Keep the catalog separate from the task-based guide. This applies the [Diátaxis distinction](https://diataxis.fr/start-here/) between practical instructions and information readers consult while working. Reuse the repository's existing project-list consistency checks to detect omitted entries.
