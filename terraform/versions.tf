terraform {
  required_version = ">= 1.6"
  required_providers {
    aws    = { source = "hashicorp/aws", version = "~> 5.60" }
    random = { source = "hashicorp/random", version = "~> 3.6" }
  }

  # Optional: keep the state in S3 so it is not only on one laptop. Create the bucket first, then uncomment.
  # backend "s3" {
  #   bucket = "impactmesh-terraform-state-<account-id>"
  #   key    = "backend/terraform.tfstate"
  #   region = "ap-south-1"
  # }
}

provider "aws" {
  region = var.region
  default_tags { tags = { Project = var.project, Part = "backend", ManagedBy = "terraform" } }
}
