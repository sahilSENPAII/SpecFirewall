# Bitbucket merge-check spike

Use a separate Forge app and a disposable target branch in `one-atlas-zhii/demo-repo`. The check defaults to failing until its environment is explicitly set to pass.

1. From this folder, run `forge register specfirewall-merge-spike`, then `forge deploy --environment development`. Registration adds the new spike app ID to `manifest.yml`. Keep that ID change in the deployment checkout.
2. From this spike folder, run `forge install` and select Bitbucket, the development environment, and `one-atlas-zhii`.
3. Open **Workspace settings → Workflow → Custom merge checks** and enable the feature. In **demo-repo → Repository settings → Workflow → Custom merge checks**, add **SpecFirewall merge spike** as **Required** for the disposable target branch.
4. Create a PR into that branch and attempt a merge. Confirm Bitbucket blocks it and displays the spike check's failure message.
5. After Anurag confirms the block, the person who deployed the app runs `forge variables set --environment development SPIKE_RESULT pass` and redeploys the same environment. Anurag retries the PR and confirms the merge into the disposable branch succeeds.
6. Remove the repository's test check configuration after the spike. Record the outcome in `CONTEXT.md` on `main`.
