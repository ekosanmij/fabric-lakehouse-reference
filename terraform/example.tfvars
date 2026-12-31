capacities = { dev = "fabric-nonprod", test = "fabric-nonprod", prod = "fabric-prod" }

groups = {
  engineers = "00000000-0000-0000-0000-000000000001"
  release   = "00000000-0000-0000-0000-000000000002"
  readers   = "00000000-0000-0000-0000-000000000003"
}

tenant_id = "00000000-0000-0000-0000-000000000004"

git = {
  owner         = "your-account"
  repository    = "fabric-lakehouse-reference"
  connection_id = "00000000-0000-0000-0000-000000000005"
}
