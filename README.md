# Dino Roguelike V5 — Web project

This repository contains the web-compatible Pygame entry point for Dino Roguelike V5.

## Publish using only a Chromebook

No local Python installation or Terminal is required. GitHub Actions builds the game in the cloud and GitHub Pages hosts the result.

1. Extract `Dino_Roguelike_V5_Web_Project.zip` using the Chromebook Files app.
2. On GitHub, create a **new repository**. For the easiest setup, use the repository name `dino-roguelike-v5-web` and choose **Public** (GitHub Pages availability depends on the account/repository plan).
3. Open the extracted `Dino_Roguelike_V5_Web` folder and upload its contents to the repository root. The root should contain `main.py`, `requirements.txt`, and `README.md`.
4. Make sure the workflow file is also in the repository at `.github/workflows/deploy.yml`. If the Chromebook file picker hides the `.github` folder, create it on GitHub:
   - Select **Add file → Create new file**.
   - Enter `.github/workflows/deploy.yml` as the filename.
   - Paste the workflow contents from the included `GITHUB_WORKFLOW_DEPLOY_YML.txt`.
   - Commit the new file to the `main` branch.
5. In the repository, open **Settings → Pages** and set **Build and deployment → Source** to **GitHub Actions**.
6. Open the **Actions** tab. The workflow named **Build and deploy Dino Roguelike V5** should start after the files are committed. If it does not, open it and select **Run workflow**.
7. Wait for the run to finish successfully. Open **Settings → Pages** to find the published site URL.

After the first successful setup, every new commit pushed to `main` will rebuild and redeploy the game automatically.

## Build requirements

GitHub Actions installs the packages from `requirements.txt`, runs `python -m pygbag --build .`, then publishes the generated `build/web` folder.

## Notes

- The original standalone `.py` file is not overwritten; `main.py` is the web-adapted copy.
- The game logic was not intentionally redesigned for this web migration.
- Browser audio may require the player to interact with the page before sounds can play.
- The first browser launch can take longer while the Pygbag runtime is downloaded and cached.
- A successful GitHub Actions build confirms packaging, but the published game should still be opened and tested in the Chromebook browser.
