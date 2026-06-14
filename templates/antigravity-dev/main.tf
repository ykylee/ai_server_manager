terraform {
  required_providers {
    coder = {
      source = "coder/coder"
    }
    docker = {
      source = "kreuzwerker/docker"
    }
  }
}

provider "docker" {}

data "coder_workspace" "me" {}
data "coder_workspace_owner" "me" {}

data "coder_parameter" "antigravity_api_key" {
  name         = "antigravity_api_key"
  display_name = "Antigravity API Key"
  description  = "API Key for Antigravity Mission Control"
  type         = "string"
}

resource "docker_image" "antigravity" {
  name = "coder-antigravity:latest"
  build {
    context    = "${path.module}"
    dockerfile = "Dockerfile"
  }
}

resource "docker_container" "workspace" {
  count = data.coder_workspace.me.start_count
  name  = "coder-${data.coder_workspace_owner.me.name}-${data.coder_workspace.me.name}"
  image = docker_image.antigravity.name

  env = [
    "ANTIGRAVITY_API_KEY=${data.coder_parameter.antigravity_api_key.value}",
    "CODER_WORKSPACE_NAME=${data.coder_workspace.me.name}",
    "CODER_AGENT_TOKEN=${coder_agent.main.token}",
    "LANG=ko_KR.UTF-8",
    "LC_ALL=ko_KR.UTF-8"
  ]

  command = ["sh", "-c", coder_agent.main.init_script]
}

resource "coder_agent" "main" {
  arch = "amd64"
  os   = "linux"
  auth = "token"

  display_apps {
    vscode       = true
    web_terminal = true
  }
}
