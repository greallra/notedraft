output "function_url" {
  value = aws_lambda_function_url.api.function_url
}

output "log_group" {
  value = aws_cloudwatch_log_group.api.name
}
