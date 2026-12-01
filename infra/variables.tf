variable "region" {
  type    = string
  default = "eu-north-1" # the only region this account's organization allows
}

variable "ssm_prefix" {
  description = "Where the secrets live in SSM Parameter Store (created by hand, never by Terraform)."
  type        = string
  default     = "/notedraft/"
}

variable "model_provider" {
  description = "anthropic or groq (see api/notedraft/llm.py)."
  type        = string
  default     = "groq"
}

variable "reserved_concurrency" {
  description = "Max Lambdas running at once: caps cost and abuse. -1 = no cap (needed on new accounts, see part 7)."
  type        = number
  default     = 2
}
