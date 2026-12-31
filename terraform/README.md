# Terraform

Creates the dev, test and prod workspaces, group access, the Git connection, the deployment pipeline and the production schedule. The items inside the workspaces come from Git.

- Only dev is connected to Git. Test and prod are filled by the deployment pipeline.
- Engineers can edit dev and view the rest. The release group deploys.
- Readers can view prod and read `gold`. Direct Lake on OneLake reads as the person viewing the report, so without that OneLake role they'd see an empty report.
- Workspaces have `prevent_destroy`, because the lakehouse goes with them.

## Use it

You need Terraform 1.8+, a Fabric capacity, three Entra groups and a storage account for the state.

1. Create a GitHub connection to your fork in Fabric and copy its id. The token stays there and out of the state file.
2. Copy `example.tfvars` to `my.tfvars` and fill it in. Add a `backend.hcl`:

   ```hcl
   resource_group_name  = "rg-terraform"
   storage_account_name = "yourstorageaccount"
   container_name       = "state"
   key                  = "fabric-lakehouse.tfstate"
   ```
3. Create the workspaces. Dev fills itself from Git.

   ```
   terraform init -backend-config=backend.hcl
   terraform apply -var-file=my.tfvars
   ```
4. Deploy dev to test, then prod, with the deployment pipeline.
5. Add these to `my.tfvars` and apply again. Fabric runs the job straight away if the date has passed.

   ```hcl
   content_deployed = true
   first_run        = "2027-02-01T06:00:00Z"
   ```
6. Add a deployment rule to `sm_property` for test and prod, using the ids from `terraform output semantic_model_parameters`. Otherwise the model keeps reading dev.

## Tests

```
terraform init -backend=false
terraform test
```

They use a mock provider, so no login is needed. Not yet applied to a real tenant.
