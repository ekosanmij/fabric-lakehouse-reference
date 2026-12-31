variable "name" {
  description = "Workspace name prefix."
  type        = string
  default     = "property"
}

variable "capacities" {
  description = "Capacity name for each stage."
  type        = object({ dev = string, test = string, prod = string })
}

variable "groups" {
  description = "Object ids of the Entra groups."
  type        = object({ engineers = string, release = string, readers = string })
}

variable "tenant_id" {
  description = "Entra tenant id."
  type        = string
}

variable "git" {
  description = "Repository for the dev workspace, and the id of a GitHub connection made in Fabric."
  type        = object({ owner = string, repository = string, connection_id = string, branch = optional(string, "main") })
}

variable "content_deployed" {
  description = "Set to true once the items are in all three workspaces."
  type        = bool
  default     = false
}

variable "first_run" {
  description = "First production run in UTC. Fabric runs it straight away if this is in the past."
  type        = string
  default     = null
}
