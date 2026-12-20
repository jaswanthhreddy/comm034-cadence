variable "subscription_id" { type = string }
variable "tenant_id" { type = string }
variable "region" { type = string }
variable "group_name" { default = "rg-cadence-comm034" }
variable "refresh" { default = "0 0 */8 * * *" }

resource "random_id" "tag" { byte_length = 5 }
locals {
  service = "cadence-${random_id.tag.hex}"
  storage = "cadence${random_id.tag.hex}"
  files = setunion(fileset("..", "*.py"), fileset("..", "*.sql"),
    fileset("..", "templates/*.html"), fileset("..", "static/*"),
  toset(["host.json", "requirements.txt", "stopwords.txt", "infra/release.py"]))
}
resource "azurerm_resource_group" "cadence" {
  name     = var.group_name
  location = var.region
  tags     = { module = "COMM034" }
}
module "storage" {
  source   = "./storage"
  group    = azurerm_resource_group.cadence.name
  location = azurerm_resource_group.cadence.location
  account  = local.storage
}
resource "azurerm_service_plan" "consumption" {
  name                = local.service
  resource_group_name = azurerm_resource_group.cadence.name
  location            = azurerm_resource_group.cadence.location
  os_type             = "Linux"
  sku_name            = "FC1"
}

resource "azurerm_function_app_flex_consumption" "web" {
  name                                           = local.service
  resource_group_name                            = azurerm_resource_group.cadence.name
  location                                       = azurerm_resource_group.cadence.location
  service_plan_id                                = azurerm_service_plan.consumption.id
  runtime_name                                   = "python"
  runtime_version                                = "3.12"
  instance_memory_in_mb                          = 2048
  maximum_instance_count                         = 40
  http_concurrency                               = 4
  https_only                                     = true
  webdeploy_publish_basic_authentication_enabled = false
  storage_container_type                         = "blobContainer"
  storage_container_endpoint                     = module.storage.package_uri
  storage_authentication_type                    = "UserAssignedIdentity"
  storage_user_assigned_identity_id              = module.storage.worker
  identity {
    type         = "SystemAssigned, UserAssigned"
    identity_ids = [module.storage.worker]
  }
  app_settings = {
    AzureWebJobsStorage__accountName = local.storage
    CADENCE_ACCOUNT                  = local.storage
    CADENCE_CLIENT                   = module.storage.client
    CADENCE_CRON                     = var.refresh
  }
  site_config {
    minimum_tls_version = "1.2"
  }
  depends_on = [module.storage]
}
resource "azurerm_role_assignment" "host" {
  role_definition_name             = "Storage Blob Data Owner"
  scope                            = module.storage.storage_id
  principal_id                     = azurerm_function_app_flex_consumption.web.identity[0].principal_id
  skip_service_principal_aad_check = true
}

resource "terraform_data" "publish" {
  triggers_replace = [
    azurerm_function_app_flex_consumption.web.id,
    sha256(join("", [for path in sort(tolist(local.files)) : filesha256("../${path}")]))
  ]
  depends_on = [azurerm_role_assignment.host]
  lifecycle {
    replace_triggered_by = [azurerm_function_app_flex_consumption.web]
  }
  provisioner "local-exec" {
    command = "python release.py"
    environment = {
      CAD_SUB     = var.subscription_id
      CAD_GROUP   = azurerm_resource_group.cadence.name
      CAD_SITE    = local.service
      CAD_ACCOUNT = local.storage
      CAD_HOST    = azurerm_function_app_flex_consumption.web.default_hostname
    }
  }
}
output "portal" {
  value = "https://${azurerm_function_app_flex_consumption.web.default_hostname}"
}
