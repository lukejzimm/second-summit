# Second Summit Outfitters

A read-only Flask website that reads inventory from Azure PostgreSQL and product profiles from MongoDB Atlas. One Docker image runs on three hosts.

| Host | How it runs | Address |
|---|---|---|
| Homelab (Proxmox, Ubuntu VM) | Docker Compose | `http://<homelab-vm-ip>:8080` |
| Azure VM (Ubuntu) | Docker Compose + Caddy | `https://<label>.<region>.cloudapp.azure.com` |
| Azure App Service | Container from Docker Hub | `https://<app-name>.azurewebsites.net` |

Do the steps in order. Each ends with a check; do not move on until it passes. Azure and Atlas button labels may differ slightly from what is written here.

---

## Step 0. Remove the Windows VM

In the Azure portal, delete the Windows VM and tick the options to delete its OS disk, network interface and public IP with it. Then open the resource group and delete any other leftovers from that VM (disk, public IP, network security group, virtual network).

**Delete those resources one at a time. Do not delete the resource group if your PostgreSQL server is in it.**

Check: the PostgreSQL server is still listed, and nothing from the Windows VM remains.

## Step 1. Run the site on your homelab

### 1a. Create the VM and install Docker

In Proxmox, create an **Ubuntu Server 24.04** virtual machine (2 cores, 2 GB RAM, 20 GB disk is plenty) with OpenSSH enabled. On that VM:

```bash
sudo apt update
sudo apt install -y ca-certificates curl unzip git
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
sudo tee /etc/apt/sources.list.d/docker.sources <<EOF
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: $(. /etc/os-release && echo "${UBUNTU_CODENAME:-$VERSION_CODENAME}")
Components: stable
Architectures: $(dpkg --print-architecture)
Signed-By: /etc/apt/keyrings/docker.asc
EOF
sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo usermod -aG docker $USER
```

Log out and back in, then run `docker run hello-world`.

### 1b. Allow your home IP to reach the databases

On the homelab VM, run `curl -4 https://ifconfig.me`. Add that address to:

- Azure: PostgreSQL server > **Networking** > firewall rules
- Atlas: **Network Access** (IP access list)

### 1c. Make the database user read-only

In pgAdmin, as the **admin** user on the `shop` database, run `scripts/postgres_readonly.sql` (from the unzipped folder). The result should list only `SELECT`. Your Atlas `shop_app` user is already read-only. If you ever rerun your seed script, it drops the tables, so run this script again.

### 1d. Start the site

Copy the zip to the VM (from your computer: `scp second-summit.zip <user>@<homelab-vm-ip>:~`), then:

```bash
unzip second-summit.zip
cd second-summit
cp .env.example .env
nano .env              # Docker Hub username, database host, passwords, Mongo URI
chmod 600 .env
docker compose up -d --build
sleep 10
curl http://localhost:8080/health
```

Notes for `.env`:

- Leave `IMAGE_BASE_URL` empty for now.
- Put the real password inside `MONGO_URI`. If it contains characters such as `@ : / ? # %`, URL-encode them there. `PG_PASSWORD` is **not** URL-encoded.

Check: `/health` returns `"status":"ok"`, and `http://<homelab-vm-ip>:8080` shows your items. Browse Home, Shop, one item, and Insights.

## Step 2. Save the code and publish the image

Create an empty GitHub repository, then:

```bash
git init -b main
git add .
git status             # .env must NOT be in this list
git commit -m "Second Summit website 1.0.0"
git remote add origin https://github.com/<github-username>/second-summit.git
git push -u origin main
```

Git may first ask you to set `user.name` and `user.email`. When pushing, use a GitHub personal access token instead of your password.

Push the image to Docker Hub (use a Docker Hub access token as the password):

```bash
docker login -u <dockerhub-username>
docker compose push
docker image inspect --format '{{index .RepoDigests 0}}' <dockerhub-username>/second-summit:1.0.0
```

Save the digest (`sha256:...`) for your slides. A public repository is simplest; the image holds no passwords or product photos.

Check: Docker Hub shows tag `1.0.0`.

## Step 3. Put the images in Blob Storage

The `product-images/` folder has 15 labeled illustrations. To use real photos, replace them with JPG files of the **same names** (only photos you took or are licensed to use).

1. Create a **storage account** (Standard performance, LRS redundancy) in the same region as your database.
2. Storage account > **Settings > Configuration** > set **Allow Blob anonymous access** to **Enabled**, then Save.
3. **Containers** > add `product-images` with anonymous access level **Blob** (read single files, no listing).
4. Upload the 15 `.jpg` files.
5. Open `https://<account>.blob.core.windows.net/product-images/GEAR-001.jpg` in a private window. The picture should appear.
6. In the homelab `.env`, set `IMAGE_BASE_URL=https://<account>.blob.core.windows.net/product-images`
7. From the computer where you ran your MongoDB seed script, in the `second-summit` folder, run this with your Atlas **admin** connection string:
   ```bash
   mongosh "<admin-connection-string>" --file scripts/use_blob_images.js
   ```
8. On the homelab: `docker compose up -d`

Check: the script reports 15 profiles updated, and images on the homelab site load from `blob.core.windows.net` (right-click > open image in new tab).

## Step 4. Deploy to App Service

1. **Create a resource > Web App.**
   - Publish: **Container**. Operating system: **Linux**.
   - Region: same as the database.
   - Plan: **Basic B1** (check the price shown). The Free F1 plan has a daily CPU limit that can interrupt a demo.
2. **Container** tab:
   - Image source: **Other container registries** (Docker Hub), public
   - Registry server URL: `https://index.docker.io`
   - Image and tag: `<dockerhub-username>/second-summit:1.0.0`
   - Port, if asked: `8000`. Startup command: blank.
3. After creation, open **Settings > Environment variables** and add these. **No quotes around values.**

   | Name | Value |
   |---|---|
   | `WEBSITES_PORT` | `8000` |
   | `HOST_LABEL` | `Azure App Service` |
   | `PG_HOST` | your server's `...postgres.database.azure.com` name |
   | `PG_PORT` | `5432` |
   | `PG_DATABASE` | `shop` |
   | `PG_USER` | `shop_app` |
   | `PG_PASSWORD` | the password |
   | `PG_SSLMODE` | `require` |
   | `MONGO_URI` | the `shop_app` connection string |
   | `MONGO_DATABASE` | `shop` |
   | `IMAGE_BASE_URL` | your container URL, no trailing slash |

4. Find the app's **outbound IP addresses** (the web app's Networking or Properties page). Add **all** of them, including the additional possible ones, to the PostgreSQL firewall and the Atlas IP list.
5. In the configuration settings: **HTTPS Only** on, minimum TLS **1.2**, **Always On** on, **FTP** disabled.
6. **Monitoring > Health check**: path `/healthz`.
7. Restart the app.

Check: `https://<app-name>.azurewebsites.net/health` returns `ok`, the footer says **Azure App Service**, and images come from Blob Storage.

## Step 5. Deploy to an Ubuntu Azure VM

### 5a. Create it

- Image: **Ubuntu Server 24.04 LTS, x64**
- Size: **B2ats_v2**, or **B1s** if that is unavailable. Both are listed in the Azure for Students free monthly hours (750 per size, first 12 months for new customers). Confirm the portal marks your choice as eligible. Do not pick B2pts_v2: it is ARM, and an image built on your homelab is x64.
- OS disk: **64 GiB Premium SSD (P6)**, the free-eligible size
- Authentication: **SSH public key**, user `azureuser`. Download the key.
- Inbound ports: 22, 80, 443
- Leave auto-shutdown off for demo days

Then:

1. VM > **Networking**: change the SSH (22) rule source from *Any* to **My IP address**. Do not open port 8000 or any database port.
2. Open the VM's **public IP** resource > **Configuration** > set a **DNS name label**. Confirm the IP is **Static**.
3. Add the VM's public IP to the PostgreSQL firewall and the Atlas IP list.

### 5b. Set it up

SSH in: `ssh -i <key.pem> azureuser@<dns-name>`. Add swap, because these sizes have only 1 GB of RAM:

```bash
sudo fallocate -l 2G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
sudo apt update && sudo apt upgrade -y
mkdir -p ~/second-summit
```

Install Docker with the same commands as step 1a, then log out and back in.

The VM needs only three files, not the source code. Copy the key to your homelab VM, run `chmod 600 <key.pem>`, then from the homelab `second-summit` folder:

```bash
scp -i <key.pem> compose.vm.yaml Caddyfile .env azureuser@<dns-name>:~/second-summit/
```

The SSH rule allows one public IP, so do this from the same home network.

On the Azure VM:

```bash
cd ~/second-summit
nano .env     # set SITE_ADDRESS=<label>.<region>.cloudapp.azure.com
chmod 600 .env
docker compose -f compose.vm.yaml up -d
docker compose -f compose.vm.yaml ps
docker compose -f compose.vm.yaml logs caddy
```

`SITE_ADDRESS` is the name only, without `https://`.

Check: `https://<dns-name>/health` returns `ok` with a valid certificate. Reboot (`sudo reboot`), wait two minutes, and confirm the site comes back on its own.

## Step 6. Security evidence

Screenshot each item. Blur passwords, keys and connection strings.

| Control | Where to show it |
|---|---|
| HTTPS on both Azure sites | Browser certificate; App Service HTTPS Only |
| Read-only database accounts | Output of `postgres_readonly.sql`; Atlas user role |
| Database IP allowlists | PostgreSQL Networking; Atlas Network Access |
| SSH keys, port 22 limited to your IP | VM network security group |
| Secrets kept out of code and image | `.gitignore`, `.dockerignore`, environment variable names only |
| Hardened container | `compose.vm.yaml`: read-only filesystem, dropped capabilities; Dockerfile non-root user |
| Image storage limits | Container access level **Blob** (no listing) |

Once the specific IP rules work, **untick "Allow public access from any Azure service"** on the PostgreSQL server, then test all three sites again.

Be ready to name the limits: the databases and images have public endpoints (protected by allowlists, or deliberately public for images), and the VM stores secrets in a file its administrator can read.

## Step 7. Monitoring evidence

**App Service**

1. **App Service logs**: turn on application logging to the file system, then open **Log stream**.
2. **Metrics**: chart Requests, Response Time, and the HTTP 4xx and server error counts.
3. **Alerts**: create a rule on Requests (total greater than 50 in 5 minutes) with an email action group.

**VM**

1. **Metrics**: chart Percentage CPU and available memory.
2. **Alerts**: CPU percentage greater than 70, same action group. To test it, temporarily lower the threshold to just above idle.
3. Logs: `docker compose -f compose.vm.yaml logs --tail 50 web` and `docker stats --no-stream`.

**Generate traffic** (from any Linux machine), then find it in the charts and email:

```bash
for i in $(seq 1 200); do curl -s -o /dev/null https://<site>/shop; done
curl -I https://<site>/items/does-not-exist     # produces a 404
```

## Step 8. Cost comparison

Use the Azure Pricing Calculator with your region and 730 hours per month. Show list prices, then note what free allowances cover.

| Cost line | VM hosting | App Service hosting |
|---|---|---|
| Compute | VM size | B1 plan |
| OS disk | P6 disk | included |
| Public IP | static IP | included |
| **Hosting subtotal** | | |
| Shared: PostgreSQL (compute + storage) | | |
| Shared: Blob Storage and data transfer | | |
| Shared: MongoDB Atlas free cluster, Docker Hub public repository | $0 | $0 |
| Alerts and logs | | |
| **Monthly total** | | |
| Actual spend so far (Cost Management) | | |

For the recommendation, weigh cost against the work you did: on the VM you handled the OS, patching, Docker, TLS and firewall; App Service handled most of that.

Set a **budget alert** in Cost Management. A stopped PostgreSQL server restarts automatically after 7 days. A VM must show **Stopped (deallocated)** to stop compute charges. A B1 App Service plan bills until you delete it or move it to Free.

## Step 9. Before you submit

- [ ] All three `/health` pages return `ok`; footers show the right host and the same version
- [ ] Both Azure hosts run `second-summit:1.0.0` (compare the digest with `docker image inspect` on the VM; show the tag in App Service)
- [ ] App Service images load from Blob Storage
- [ ] PostgreSQL, VM and App Service are **running**, and stay running through grading
- [ ] Access URLs are in your submission; no secrets in slides
- [ ] After grading: delete the Azure resources

---

## Troubleshooting

| Symptom | Likely cause |
|---|---|
| `/health` says postgres `unreachable` | Host's IP missing from firewall, wrong `PG_PASSWORD`, or server stopped. Check the web logs: `docker compose logs web` |
| `/health` says mongodb `unreachable` | IP missing from Atlas list, wrong password, or password not URL-encoded |
| App Service shows "Application Error" | Image name or tag wrong, or `WEBSITES_PORT` missing. Read Log stream. |
| "Photo unavailable" | `IMAGE_BASE_URL` empty on that host. Set it and restart. |
| Broken images | Anonymous access off, or file name case differs (`GEAR-001.jpg`) |
| VM has no certificate | Port 80 or 443 closed, or `SITE_ADDRESS` differs from the DNS label. Read the caddy logs. |
| `docker: permission denied` | Log out and back in after `usermod` |

## Releasing a change

1. Edit the code, set a new `APP_VERSION` (for example `1.0.1`) in the homelab `.env`.
2. `docker compose up -d --build`, test, then `docker compose push`.
3. VM: set the same `APP_VERSION`, then run `docker compose -f compose.vm.yaml pull` and `docker compose -f compose.vm.yaml up -d`.
4. App Service: change the image tag in the container settings (Deployment Center) and restart.
