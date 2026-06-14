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

provider "coder" {}
provider "docker" {}

data "coder_workspace" "me" {}
data "coder_workspace_owner" "me" {}

variable "openai_api_key" {
  type        = string
  description = "OpenAI API key for Codex CLI"
  sensitive   = true
}

resource "docker_image" "workspace" {
  name = "coder-codex-noclone:latest"
  build {
    context    = "${path.module}"
    dockerfile = "Dockerfile"
  }
}

resource "docker_container" "workspace" {
  count = data.coder_workspace.me.start_count
  name  = "coder-${data.coder_workspace_owner.me.name}-${data.coder_workspace.me.name}"
  image = docker_image.workspace.name

  env = [
    "OPENAI_API_KEY=${var.openai_api_key}",
    "CODER_WORKSPACE_NAME=${data.coder_workspace.me.name}",
    "CODER_WORKSPACE_OWNER=${data.coder_workspace_owner.me.name}",
  ]

  command = ["sleep", "infinity"]
}

resource "coder_agent" "main" {
  arch = "amd64"
  os   = "linux"

  display_apps {
    vscode = true
    web_terminal = true
  }
}

resource "coder_app" "terminal" {
  agent_id     = coder_agent.main.id
  slug         = "terminal"
  display_name = "Terminal"
  icon         = "/icon/terminal.svg"
  command      = "bash"
}
