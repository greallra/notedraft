locals {
  name = "notedraft-api"
}

data "aws_caller_identity" "me" {}

# --- Logs: created here so they expire, instead of Lambda creating a group that keeps logs forever ---
resource "aws_cloudwatch_log_group" "api" {
  name              = "/aws/lambda/${local.name}"
  retention_in_days = 14
}

# --- IAM role: what the Lambda may do (and nothing else) ---
data "aws_iam_policy_document" "assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"] # only the Lambda service can use this role
    }
  }
}

resource "aws_iam_role" "api" {
  name               = local.name
  assume_role_policy = data.aws_iam_policy_document.assume.json
}

data "aws_iam_policy_document" "api" {
  statement {
    sid       = "WriteOwnLogs"
    actions   = ["logs:CreateLogStream", "logs:PutLogEvents"]
    resources = ["${aws_cloudwatch_log_group.api.arn}:*"]
  }
  statement {
    sid       = "ReadOwnSecrets"
    actions   = ["ssm:GetParameters"]
    resources = ["arn:aws:ssm:${var.region}:${data.aws_caller_identity.me.account_id}:parameter${var.ssm_prefix}*"]
  }
  statement {
    sid       = "DecryptViaSsmOnly" # the KMS key can only be used through SSM, not directly
    actions   = ["kms:Decrypt"]
    resources = ["*"]
    condition {
      test     = "StringEquals"
      variable = "kms:ViaService"
      values   = ["ssm.${var.region}.amazonaws.com"]
    }
  }
}

resource "aws_iam_role_policy" "api" {
  role   = aws_iam_role.api.id
  policy = data.aws_iam_policy_document.api.json
}

# --- The code: infra/build.sh fills build/package, Terraform zips it ---
data "archive_file" "api" {
  type        = "zip"
  source_dir  = "${path.module}/build/package"
  output_path = "${path.module}/build/lambda.zip"
}

resource "aws_lambda_function" "api" {
  function_name    = local.name
  role             = aws_iam_role.api.arn
  runtime          = "python3.12"
  architectures    = ["arm64"]               # Graviton: ~20% cheaper than x86, and matches build.sh
  handler          = "notedraft.app.handler" # the Mangum object in app.py
  filename         = data.archive_file.api.output_path
  source_code_hash = data.archive_file.api.output_base64sha256 # code changed -> new deploy
  memory_size      = 512
  timeout          = 60 # a model call can take 20-40 s

  reserved_concurrent_executions = var.reserved_concurrency

  logging_config {
    log_format = "Text"
    log_group  = aws_cloudwatch_log_group.api.name
  }

  environment {
    variables = {
      SSM_PREFIX     = var.ssm_prefix # not a secret: just where to find them
      MODEL_PROVIDER = var.model_provider
    }
  }

  depends_on = [aws_iam_role_policy.api] # permissions exist before the first cold start
}

# --- The public URL ---
resource "aws_lambda_function_url" "api" {
  function_name      = aws_lambda_function.api.function_name
  authorization_type = "NONE" # public: the app's x-api-key check is the lock
}

# Since Oct 2025 a public URL needs BOTH permissions, or every request gets a 403.
resource "aws_lambda_permission" "url" {
  statement_id           = "FunctionURLAllowPublicAccess"
  action                 = "lambda:InvokeFunctionUrl"
  function_name          = aws_lambda_function.api.function_name
  principal              = "*"
  function_url_auth_type = "NONE"
}

resource "aws_lambda_permission" "url_invoke" {
  statement_id             = "FunctionURLInvokeAllowPublicAccess"
  action                   = "lambda:InvokeFunction"
  function_name            = aws_lambda_function.api.function_name
  principal                = "*"
  invoked_via_function_url = true # only through the URL, not a direct Invoke API call
}
