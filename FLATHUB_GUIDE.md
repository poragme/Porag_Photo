# Flathub submission — do-it-yourself guide

Flathub's rules require the **app author personally** to open the submission
pull request and talk to the reviewers. Their checklist includes this line,
which only Fuad can honestly tick:

> "I have not used AI tools or agents to generate or automate this
> submission pull request or its review interactions."

An earlier PR (flathub/flathub#11533) was auto-closed by Flathub's
submission-checker bot because the checklist was missing. Do **not** reopen
it — open a fresh PR yourself, following the steps below.

## What is already prepared for you

- Your fork: https://github.com/poragme/flathub — branch `add-porag-photo`
  already contains the three submission files:
  - `io.github.poragme.PoragPhoto.json` (the manifest)
  - `io.github.poragme.PoragPhoto.desktop`
  - `io.github.poragme.PoragPhoto.metainfo.xml`
- The manifest builds Pillow from source and Porag Photo from
  https://github.com/poragme/Porag_Photo tag `v1.0.0`.

## Steps (on your PC)

1. **Build and test the Flatpak locally** (Flathub expects this):
   ```sh
   flatpak install -y flathub org.flatpak.Builder
   flatpak remote-add --if-not-exists --user flathub https://dl.flathub.org/repo/flathub.flatpakrepo
   git clone https://github.com/poragme/flathub.git -b add-porag-photo
   cd flathub
   flatpak run --command=flathub-build org.flatpak.Builder --install io.github.poragme.PoragPhoto.json
   flatpak run io.github.poragme.PoragPhoto
   ```
2. **Record a short video** of Porag Photo running on Linux (screen
   recorder), showing the main tools. You will attach this video to the PR.
3. **Open the PR yourself** in your browser:
   https://github.com/poragme/flathub/tree/add-porag-photo → "Contribute" →
   "Open pull request", base repository `flathub/flathub`, base branch
   **`new-pr`**, title: `Add io.github.poragme.PoragPhoto`
4. **In the PR body**, write in your own words and tick every checklist box:
   - A brief description of the application
   - Attach the video from step 2
   - The Flatpak ID follows all the rules in the Flathub requirements
   - You have read and followed all the submission guidelines
   - The application has a meaningful development history, evidence of
     real-world use, and a clear commitment to ongoing maintenance
   - **AI disclosure:** disclose honestly that the application was
     developed with AI assistance (this is required by Flathub's
     Generative AI policy — disclosing is fine, hiding it is not)
   - You have not used AI tools or agents to generate or automate the
     submission PR or its review interactions (true if you do this PR
     and the replies yourself)
   - Your role in the project: **author / developer**
   - Why the app needs `--filesystem=home`: to open and save the user's
     own picture files anywhere in their home directory.
5. **Reply to reviewers yourself.** If they ask for manifest changes, you
   can ask Muse how to make them, but write and post the replies and push
   the changes under your own account.

## Notes

- Review is done by volunteers; it can take days to weeks.
- After approval, Flathub creates a repo `flathub/io.github.poragme.PoragPhoto`
  and you get write access — accept the invitation within a week
  (GitHub two-factor authentication must be on).
