# Auto SolidWorks Drawing

[简体中文](README.md) | English

A Codex skill for SolidWorks engineering drawings: reusable templates, aligned views, direct annotations, sorted baseline dimensions, part deduplication, and verified DWG/DXF/PDF delivery.

Designed for tube frames, drilled/slotted plates, and sheet-metal drawing workflows. It combines agent instructions with runnable Python tools; it is not a standalone SolidWorks add-in or an arbitrary image-to-manufacturing-drawing converter.

## Quick install

With Node.js, npm, and Git available:

```bash
npx skills add DONGJIIN/auto-solidworks-drawing
```

For a non-interactive project-local Codex installation:

```bash
npx skills add DONGJIIN/auto-solidworks-drawing --agent codex --yes --copy
```

The second command was tested in an isolated directory: the CLI discovered one skill and installed it under `.agents/skills/auto-solidworks-drawing`. The basic command opens the installer selection flow. Existing global skills were not overwritten during validation.

Installing the skill does **not** install Python packages, SolidWorks, or the parent automation skill. Install Python 3.10+ and the dependencies from this skill's `requirements.txt`. Native DWG export also requires Windows, a running SolidWorks 2024 instance, and the [solidworks-automation skill](https://github.com/wzyn20051216/solidworks-automation-skill).

Manual Codex installation is also supported:

```powershell
git clone https://github.com/DONGJIIN/auto-solidworks-drawing.git "$env:USERPROFILE\.codex\skills\auto-solidworks-drawing"
python -m pip install -r "$env:USERPROFILE\.codex\skills\auto-solidworks-drawing\requirements.txt"
```

Use `$CODEX_HOME/skills` instead if you have configured a custom Codex home. Back up an existing directory before replacing it.

## What it does

- Places hole, slot, and radius dimensions directly on views instead of substituting coordinate tables.
- Merges hole and slot positions sharing the same datum, removes duplicate coordinates, and sorts them from smallest to largest, nearest to farthest from the view.
- Separates local feature sizes from baseline position stacks. A visually tidy stack must not change the design datum or introduce a closed tolerance chain.
- Requires aligned projections; defaults to first-angle projection for GB/T-style drawings.
- Requires complete geometry checks before merging identical parts and aggregating their quantities. Mirror-image parts are not automatically identical.
- Distinguishes formed sheet-metal drawings, flat-pattern manufacturing drawings, and conversion of original part features.
- Checks native export read-back dimensions, tolerances, outline geometry, ordering, and text collisions. Exports one PDF page per frame at the actual physical paper size.

![Fictitious validation part showing sorted baseline dimensions](docs/images/demo.png)

The image is a fictitious validation part, not a manufacturing deliverable.

## Ask your agent

```text
Use $auto-solidworks-drawing to update drawings from the current SolidWorks model.
Use my DWG template and aligned first-angle views.
Place dimensions directly on views, and sort shared-datum positions from small to large.
Deduplicate identical parts and use the material, quantity and tolerances I provide.
Verify the output before replacing the final DWG, DXF and PDF files.
```

For sheet metal with factory-calculated unfolding:

```text
Use $auto-solidworks-drawing to create formed-dimension drawings for these sheet-metal parts.
Preserve my formed geometry and hole positions.
State that the fabrication shop must calculate the bend radius, unfolding and bend deduction.
Do not issue an unconfirmed flat pattern as a cutting drawing.
```

Provide the model/assembly, configuration, template, material, quantities, tolerances, fabrication requirements, and output directory. Values from an earlier project are not new design defaults.

## Command-line tools

The builder consumes verified projected geometry and dimension parameters prepared by the agent. See the [job format](references/job-spec.md).

```bash
python scripts/drawing_toolkit.py build job.json --dxf work/source.dxf --manifest work/manifest.json
python scripts/export_solidworks.py --pid 12345 --input work/source.dxf --dwg work/final.dwg --roundtrip work/native.dxf
python scripts/drawing_toolkit.py review work/source.dxf --manifest work/manifest.json --native work/native.dxf --report work/review.json
python scripts/drawing_toolkit.py render work/native.dxf --manifest work/manifest.json --native --pdf work/final.pdf --previews work/previews
```

Replace `12345` with the verified running SolidWorks process ID. The exporter does not overwrite existing files unless `--overwrite` is explicitly supplied. Use `--automation-scripts` if the parent skill's scripts are installed elsewhere. Non-ASCII Windows environments can use `python -X utf8`.

## Compatibility and validation

- The headless builder supports millimetres, 1:1 views, A2 or larger example frames, lines, arcs, circles, rectangles, and linear/diameter/radius dimensions.
- Native export was tested on Windows with SolidWorks 2024. This specific exporter stops on unverified SolidWorks versions; use a version-appropriate native workflow for other versions.
- Complex geometry, different scales, and specialized drawing views require native drawing tools and additional verification.
- The example frame is configurable and does not establish full compliance with every drafting standard.
- Local regression tests and native round-trip validation were performed. GitHub Actions runs headless tests only, without SolidWorks.
- Automated checks do not replace fabrication review. Inspect all pages, including leaders, short dimensions, symbols, and title blocks.

```bash
python scripts/test_drawing_toolkit.py
```

## Discovery

[View on skills.sh](https://skills.sh/DONGJIIN/auto-solidworks-drawing/auto-solidworks-drawing). Directory visibility and installation metrics are maintained by skills.sh and may update asynchronously. A successful CLI installation does not by itself prove a ranking or featured placement.

The CLI's discovery and telemetry behavior is documented by [skills.sh](https://skills.sh/docs/faq). This project does not guarantee automatic listing or a particular ranking.

## Adjacent-view projections and tolerance review

The drawing rules now cover bore-wall projections between tube faces, hole and slot projections in sheet-thickness views, symmetric dimensioning, per-dimension tolerance scope, and verification of model-space delivery. See the [projection and tolerance review guide (Chinese)](references/view-projection-review.md) and [SolidWorks runtime notes (Chinese)](references/solidworks-runtime.md).

These are assistant execution and review rules. Projections must still be derived from current model geometry, with native views used for complex occlusion. The bundled scripts do not add automatic hidden-line recognition for arbitrary 3D models. The executor must configure model-space export explicitly; setting `$TILEMODE` in the source DXF alone is insufficient.
