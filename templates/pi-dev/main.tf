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

data "coder_parameter" "gemini_api_key" {
  name         = "gemini_api_key"
  display_name = "Gemini API Key"
  description  = "API Key for Gemini models used by pi.dev"
  type         = "string"
}

resource "docker_image" "pi_dev" {
  name = "coder-pi-dev:latest"
  build {
    context    = "${path.module}"
    dockerfile = "Dockerfile"
  }
}

resource "docker_container" "workspace" {
  count = data.coder_workspace.me.start_count
  name  = "coder-${data.coder_workspace_owner.me.name}-${data.coder_workspace.me.name}"
  image = docker_image.pi_dev.name

  env = [
    "GOOGLE_API_KEY=${data.coder_parameter.gemini_api_key.value}",
    "PI_API_KEY=${data.coder_parameter.gemini_api_key.value}",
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
