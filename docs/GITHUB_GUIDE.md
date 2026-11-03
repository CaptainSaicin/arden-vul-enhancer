# Publishing Arden Vul Enhancer to GitHub

The source ZIP is a repository-ready project. It includes a complete Python application, launch scripts, license notices, tests, source data, and a GitHub Actions build workflow. **Do not upload the source Complete PDF, the blue/black maps PDFs, or any enhanced output PDF**; they are user-provided commercial content, not part of the app.

## First upload (GitHub website)

1. Sign in to GitHub and select **New repository**. Name it something like `arden-vul-enhancer`. Create an empty repository without the GitHub-generated README or license (both are already provided).
2. Unzip this source archive. Open the top-level `arden-vul-enhancer` folder, where you can see `README.md`, `pyproject.toml`, `.github/`, `arden_vul_enhancer/`, and `docs/`.
3. In your empty GitHub repository, choose **Add file > Upload files**, then upload the *contents* of the extracted project folder, not the ZIP itself. Some browser upload interfaces omit folders beginning with a period (`.github` or `.gitignore`); check that both arrived. If they do not, use the Git method below.
4. Commit the source files. Check that no commercial PDFs or `.venv/` files were committed.
5. To build downloadable desktop apps, go to **Actions > Build desktop downloads > Run workflow**. Build artifacts are attached to the workflow run for the supported operating systems. Platform build results should be reviewed before publication.

## First upload or updating a repository (Git)

From a terminal opened in the extracted project directory:

```bash
git init
git add .
git commit -m "Add optional linked blue/black Arden Vul maps"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/arden-vul-enhancer.git
git push -u origin main
```

For an existing repository, copy the updated application files into your local checkout, keeping the `.github` and `docs` folders, then use:

```bash
git add .
git commit -m "Support linked maps in Arden Vul Enhancer 1.1.0"
git push
```

If you already have a remote named `origin`, skip the `git remote add origin` command. GitHub authentication may require your credential manager or a browser sign-in. Do not commit local test PDFs.

## Create a release

1. Verify tests: `python -m pip install -r requirements-build.txt` and `python -m unittest discover -s tests -v`.
2. Create and push the tag `v1.1.0`: `git tag v1.1.0` followed by `git push origin v1.1.0`. The included workflow also runs on `v*` tags.
3. In GitHub **Actions**, review the native-build job results. Download the platform ZIP artifacts.
4. Create a new GitHub **Release** for tag `v1.1.0`, upload the reviewed platform ZIPs, and publish it. The source code is automatically accessible through the repository and GitHub's auto-generated source archive.

Windows/macOS builds produced by the workflow are unsigned; signing/notarization are not included. Do not commit source PDFs to the repository or attach them to Releases.

## Optional map-link validation with your own files

You can locally check both variants with:

```bash
python -m arden_vul_enhancer "Complete.pdf" "Blue_test.pdf" --mode maps-only --maps "BlueMaps.pdf"
python -m arden_vul_enhancer "Complete.pdf" "Black_test.pdf" --mode maps-only --maps "BlackMaps.pdf"
```

Only share the utility and its open-source link data. Keep those generated test outputs private.
