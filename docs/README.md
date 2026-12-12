# Quartermaster solution showcase

The GitHub Pages site is plain HTML/CSS in this directory. It requires no
Jekyll theme, JavaScript framework, external fonts, analytics, credentials, or
application backend.

| Page | Content |
|---|---|
| [Overview](index.html) | Working capabilities, synthetic material scenario, embedded walkthrough, and current limits |
| [Architecture](architecture.html) | Government-cloud feature gaps, component choices, request flow, and identity boundaries |
| [Roadmap](roadmap.html) | Deployed bounded Explore, proposed broader discovery and separate production-readiness work |

The detailed [permission-aware chat plan](fabric-permission-aware-chat.md) remains
the implementation reference. The site distinguishes implemented features from
proposals and links to repository design documents for deeper reading.

The proposed [interim agent and ontology architecture](architecture/interim-agent-ontology.md)
describes the thin application, agent-driven discovery, governed MCP tools,
semantic catalog and eventual Fabric IQ transition. It is a discussion/build
plan, not a claim that those capabilities are deployed.

The [testing and validation record](testing-and-validation.md) compiles automated
and live checks, distinguishes their evidence limits, and provides a customer
acceptance matrix and execution-record template.

## Publishing on GitHub Pages

Creating these files does not enable Pages or publish the repository.

Before publishing, review **all files under `docs/`**, including existing
Markdown runbooks and media: selecting this folder as the publishing source
can expose those files too, even if the showcase does not link to them.
Check the organization's Pages policy, repository plan eligibility, intended
audience, and actual site visibility. A private repository does not by itself
guarantee a private Pages site. Do not change repository visibility just to
enable Pages.

After review and approval:

1. Merge the site changes through the repository's normal pull-request process.
2. Open **Settings > Pages > Build and deployment**.
3. Select **Deploy from a branch**, branch **main**, folder **/docs**, and save.
4. Wait for the GitHub Pages deployment, then check the URL shown in Settings.

Without a custom domain or organization-specific configuration, the expected
project URL is `https://coding-forge.github.io/quartermaster/`.
Relative links work under this project prefix. `.nojekyll` keeps the site a
plain static publication. No separate deployment workflow is required.

See [GitHub's publishing-source guidance](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site).

## Preview and validate

For a simple preview, run from the repository root:

```bash
python3 -m http.server 8768 --bind 127.0.0.1 --directory docs
```

Open `http://127.0.0.1:8768/`. Stop the server after use. This serves static
documentation only; it is not the application and cannot authenticate users
or query data.

With the existing application development dependencies and Playwright Chromium
installed, run from the repository root:

```bash
npm --prefix foundry/service/web run build
npm --prefix foundry/service/web run test:pages
```

Chromium also requires its Linux runtime libraries. On shared machines,
coordinate dependency setup with the environment owner rather than installing
system packages without approval.

The Pages tests start and stop their own loopback servers. Do not leave a
manual preview running on port 8768 while running them. Tests serve the site
under `/quartermaster/` and check navigation, local links/assets, mobile and
desktop overflow, transcript access, and actual video playback. The repository
validation workflow includes these tests.

## Re-record the Playwright walkthrough

```bash
npm --prefix foundry/service/web run record:demo
```

Microsoft Entra ID Government browser sign-in has been confirmed in the deployed
application. The API validates delegated user tokens before enforcing program
access.

The recording runs the same browser UI against the existing local test server.
For this recording only, Playwright substitutes synthetic sign-in configuration,
authentication, and API responses, and blocks external browser requests.
Generating the video does not initiate a live Entra login, Fabric query, Foundry
invocation, or model charge; these substitutions do not describe the deployed
application's authentication.

Generated publication assets:

- `assets/quartermaster-demo.webm`: silent browser walkthrough.
- `assets/quartermaster-demo-poster.png`: material-readiness scene.

The persistent recording banner and page copy disclose the simulated sign-in
and fixture data. The written transcript provides the equivalent walkthrough
without video. Deliberate pauses in the recording script give viewers reading
time; they are not synchronization substitutes in application tests.

Review the recording and poster before committing regenerated assets.
When changing scenes or fixtures, update the transcript and verify that the
depicted results still match the documented calculation contracts.

## Content maintenance

Revalidate Microsoft availability references before changing Government-cloud
claims. Both supply-chain and Explore must use signed-in-user OBO for Fabric;
managed identity is only for supporting services. Distinguish bounded demo
acceptance from proposed broader discovery or production readiness.
Do not imply that custom hosting is Foundry Hosted
Agents, that material timing predicts program delivery, or that this sample
provides a compliance certification.
