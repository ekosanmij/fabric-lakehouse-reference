output "workspace_ids" {
  value = { for stage, workspace in fabric_workspace.stage : stage => workspace.id }
}

output "semantic_model_parameters" {
  description = "For the sm_property deployment rules on test and prod."
  value = { for stage, lakehouse in data.fabric_lakehouse.stage : stage => {
    WorkspaceId = fabric_workspace.stage[stage].id
    LakehouseId = lakehouse.id
  } }
}
