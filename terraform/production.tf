locals {
  # Day of the month
  schedules = { pl_load = 1, pl_maintain = 2 }
}

data "fabric_lakehouse" "stage" {
  for_each     = var.content_deployed ? local.stages : []
  display_name = "lh_property"
  workspace_id = fabric_workspace.stage[each.key].id
}

data "fabric_data_pipeline" "prod" {
  for_each     = var.content_deployed ? local.schedules : {}
  display_name = each.key
  workspace_id = fabric_workspace.stage["prod"].id
}

# Workspace Viewers can't read OneLake, and Direct Lake reads as the viewer. Full addresses stay out of gold.
resource "fabric_onelake_data_access_security" "readers" {
  count        = var.content_deployed ? 1 : 0
  workspace_id = fabric_workspace.stage["prod"].id
  item_id      = data.fabric_lakehouse.stage["prod"].id
  role_name    = "GoldReaders"

  decision_rules = [{
    effect = "Permit"
    permission = [
      { attribute_name = "Path", attribute_value_included_in = ["/Tables/gold"] },
      { attribute_name = "Action", attribute_value_included_in = ["Read"] },
    ]
  }]
  members = {
    microsoft_entra_members = [{ tenant_id = var.tenant_id, object_id = var.groups.readers }]
  }
}

# A schedule in Git would also run in dev and test
resource "fabric_item_job_scheduler" "prod" {
  for_each     = var.content_deployed ? local.schedules : {}
  workspace_id = fabric_workspace.stage["prod"].id
  item_id      = data.fabric_data_pipeline.prod[each.key].id
  job_type     = "Execute"
  enabled      = true

  configuration = {
    type               = "Monthly"
    recurrence         = 1
    occurrence         = { occurrence_type = "DayOfMonth", day_of_month = each.value }
    times              = ["06:00"]
    local_time_zone_id = "GMT Standard Time"
    start_date_time    = var.first_run
    end_date_time      = "2036-12-31T00:00:00Z"
  }

  lifecycle {
    precondition {
      condition     = var.first_run != null
      error_message = "Set first_run to a date that hasn't passed yet."
    }
  }
}
