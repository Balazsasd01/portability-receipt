# Revision Lens

Install the VSIX in VS Code via Extensions → Install from VSIX. Install Portability Receipt with the pytest extra in the Python environment that has your project dependencies. Set revisionLens.executable to its absolute receipt-guard executable if it is outside PATH.

Open a trusted Git folder and run **Revision Lens: Compare Revisions** from the command palette. Choose pytest or unittest, a base revision and the test directory. Head is the current commit. The comparison runs historical code with your account permissions. Reports are stored in VS Code workspace storage and open in your browser. Use **Revision Lens: Open Last Report** to revisit the latest comparison.
