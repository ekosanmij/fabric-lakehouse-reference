locals {
  stages = toset(["dev", "test", "prod"])

  roles = {
    "dev/engineers"  = "Contributor"
    "test/engineers" = "Viewer"
    "prod/engineers" = "Viewer"
    "dev/release"    = "Contributor"
    "test/release"   = "Contributor"
    "prod/release"   = "Contributor"
    "prod/readers"   = "Viewer"
  }
}

data "fabric_capacity" "stage" {
  for_each     = local.stages
  display_name = var.capacities[each.key]

  lifecycle {
    postcondition {
      condition     = self.state == "Active"
      error_message = "The ${var.capacities[each.key]} capacity is paused. Resume it first."
    }
  }
}

resource "fabric_workspace" "stage" {
  for_each     = local.stages
  display_name = "${var.name}-${each.key}"
  description  = "Property sales, ${each.key}. Managed by Terraform."
  capacity_id  = data.fabric_capacity.stage[each.key].id

  # Deleting a workspace deletes the lakehouse
  lifecycle {
    prevent_destroy = true
  }
}

resource "fabric_spark_workspace_settings" "stage" {
  for_each     = local.stages
  workspace_id = fabric_workspace.stage[each.key].id
  environment  = { runtime_version = "2.0" }
}

resource "fabric_workspace_role_assignment" "group" {
  for_each     = local.roles
  workspace_id = fabric_workspace.stage[split("/", each.key)[0]].id
  principal    = { id = var.groups[split("/", each.key)[1]], type = "Group" }
  role         = each.value
}

# Test and prod are filled by the deployment pipeline
resource "fabric_workspace_git" "dev" {
  workspace_id            = fabric_workspace.stage["dev"].id
  initialization_strategy = "PreferRemote"

  git_provider_details = {
    git_provider_type = "GitHub"
    owner_name        = var.git.owner
    repository_name   = var.git.repository
    branch_name       = var.git.branch
    directory_name    = "/fabric"
  }
  git_credentials = {
    source        = "ConfiguredConnection"
    connection_id = var.git.connection_id
  }
}

resource "fabric_deployment_pipeline" "release" {
  display_name = "${var.name}-release"
  description  = "Moves items from dev to test to prod"

  stages = [for stage in ["dev", "test", "prod"] : {
    display_name = stage
    description  = "${var.name}-${stage}"
    is_public    = false
    workspace_id = fabric_workspace.stage[stage].id
  }]
}

resource "fabric_deployment_pipeline_role_assignment" "release" {
  deployment_pipeline_id = fabric_deployment_pipeline.release.id
  principal              = { id = var.groups.release, type = "Group" }
  role                   = "Admin"
}

# Warns only
check "prod_has_its_own_capacity" {
  assert {
    condition     = !contains([var.capacities.dev, var.capacities.test], var.capacities.prod)
    error_message = "Prod shares a capacity, so a heavy job in dev or test can slow down production reports."
  }
}
