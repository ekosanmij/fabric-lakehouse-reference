mock_provider "fabric" {
  mock_data "fabric_capacity" {
    defaults = { id = "00000000-0000-0000-0000-00000000000a", state = "Active" }
  }
  mock_data "fabric_lakehouse" {
    defaults = { id = "00000000-0000-0000-0000-00000000000b" }
  }
  mock_data "fabric_data_pipeline" {
    defaults = { id = "00000000-0000-0000-0000-00000000000c" }
  }
  mock_resource "fabric_workspace" {
    defaults = { id = "00000000-0000-0000-0000-00000000000d" }
  }
  mock_resource "fabric_deployment_pipeline" {
    defaults = { id = "00000000-0000-0000-0000-00000000000e" }
  }
}

variables {
  capacities = { dev = "nonprod", test = "nonprod", prod = "prod" }
  groups = {
    engineers = "00000000-0000-0000-0000-000000000001"
    release   = "00000000-0000-0000-0000-000000000002"
    readers   = "00000000-0000-0000-0000-000000000003"
  }
  tenant_id = "00000000-0000-0000-0000-000000000004"
  git       = { owner = "someone", repository = "repo", connection_id = "00000000-0000-0000-0000-000000000005" }
}

run "first_apply" {
  command = plan

  assert {
    condition     = toset([for w in fabric_workspace.stage : w.display_name]) == toset(["property-dev", "property-test", "property-prod"])
    error_message = "There should be one workspace for each stage."
  }
  assert {
    condition     = alltrue([for k, r in fabric_workspace_role_assignment.group : r.role == "Viewer" if endswith(k, "/engineers") && !startswith(k, "dev/")])
    error_message = "Engineers must not be able to change test or prod."
  }
  assert {
    condition     = [for k, r in fabric_workspace_role_assignment.group : "${k}=${r.role}" if endswith(k, "/readers")] == ["prod/readers=Viewer"]
    error_message = "Readers should only be able to view prod."
  }
  assert {
    condition     = alltrue([for r in fabric_workspace_role_assignment.group : r.principal.type == "Group"])
    error_message = "Access should go to groups, not people."
  }
  assert {
    condition     = join(",", [for s in fabric_deployment_pipeline.release.stages : s.display_name]) == "dev,test,prod"
    error_message = "The stages are in the wrong order."
  }
  assert {
    condition     = length(fabric_item_job_scheduler.prod) + length(fabric_onelake_data_access_security.readers) == 0
    error_message = "Nothing should depend on items before they've been deployed."
  }
}

run "after_content_is_deployed" {
  command = plan
  variables {
    content_deployed = true
    first_run        = "2027-02-01T06:00:00Z"
  }

  assert {
    condition     = toset(flatten([for r in fabric_onelake_data_access_security.readers[0].decision_rules : [for p in r.permission : p.attribute_value_included_in if p.attribute_name == "Path"]])) == toset(["/Tables/gold"])
    error_message = "Readers must only get gold. Bronze and silver hold full addresses."
  }
  assert {
    condition     = fabric_item_job_scheduler.prod["pl_maintain"].configuration.occurrence.day_of_month > fabric_item_job_scheduler.prod["pl_load"].configuration.occurrence.day_of_month
    error_message = "Maintenance should run after the load."
  }
}

run "a_schedule_needs_a_start_date" {
  command = plan
  variables {
    content_deployed = true
  }
  expect_failures = [fabric_item_job_scheduler.prod]
}

run "warns_when_prod_shares_a_capacity" {
  command = plan
  variables {
    capacities = { dev = "shared", test = "shared", prod = "shared" }
  }
  expect_failures = [check.prod_has_its_own_capacity]
}
