# Commands for Cairin on AWS. Sign in with `aws login` and start Docker first.
# Terraform shows its plan and asks for a "yes" before it changes anything.

REPO = $(shell terraform -chdir=infra output -raw image_repository)

.PHONY: build dump up storage push app down
.NOTPARALLEL:

# After a change to the code: build the backend image and the chat page.
build:
	docker build --provenance=false -t cairin-api .
	cd frontend && npm ci && VITE_API_BASE_URL=. npm run build

# After a change to the documents: publish the local index and copy it to a file.
dump:
	docker start cairin-postgres
	until docker exec cairin-postgres pg_isready -q -h localhost -U postgres; do sleep 1; done
	CAIRIN_DATABASE_URL=postgresql://postgres:local@localhost:5433/cairin uv run --extra aws cairin publish
	docker exec cairin-postgres pg_dump -U postgres -d cairin -Fc --no-owner --no-acl > data/cairin.dump.new
	mv data/cairin.dump.new data/cairin.dump

# Create the application and print its address. It is billed until `make down`.
up: storage push app

storage:
	terraform -chdir=infra init -input=false
	terraform -chdir=infra apply

# The servers use the exact image that was pushed, so its digest is saved for Terraform.
push:
	aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin $(firstword $(subst /, ,$(REPO)))
	docker tag cairin-api $(REPO):latest
	docker push $(REPO):latest
	digest=$$(docker buildx imagetools inspect $(REPO):latest --format '{{.Manifest.Digest}}') && \
		echo "image_digest = \"$$digest\"" > infra/app/terraform.tfvars

app:
	terraform -chdir=infra/app init -input=false
	terraform -chdir=infra/app apply

# Remove the application, the image, and the index copy. Only the free cost alerts stay.
down:
	terraform -chdir=infra/app destroy
	terraform -chdir=infra destroy -target=aws_ecr_repository.api -target=aws_s3_bucket.index
