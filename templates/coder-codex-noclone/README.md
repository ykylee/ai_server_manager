# Coder Template: Codex (No Repo Clone)

This template creates a clean Linux workspace with common dev tools, without cloning any repository.

## What It Sets Up

- Ubuntu 24.04 workspace container
- `git`, `curl`, `python3`, `ripgrep`, and shell tooling
- Empty `/workspace` directory
- `OPENAI_API_KEY` passed from Coder template variable

## What It Does Not Do

- No automatic repository clone
- No project-specific bootstrap scripts

## Usage

1. In Coder, create/import a template from this directory:
   - `templates/coder-codex-noclone`
2. Provide `openai_api_key` when creating the workspace.
3. Start the workspace and open terminal.
4. Clone any repo manually when ready:

```bash
cd /workspace
git clone <your-repo-url>
```

## Notes

- Keep the API key in Coder secrets/variables, not in source control.
- If your Codex CLI install path differs, add installation steps in `Dockerfile`.
