terraform {
  required_version = ">= 1.8, < 2.0"

  required_providers {
    fabric = {
      source  = "microsoft/fabric"
      version = "1.16.0"
    }
  }

  # Settings are in backend.hcl
  backend "azurerm" {
    use_azuread_auth = true
  }
}

provider "fabric" {
  # For fabric_onelake_data_access_security
  preview = true
}
