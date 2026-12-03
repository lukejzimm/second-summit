apt upgrade -y
apt upgrade
sudo apt upgrade
sudo apt install -y ca-certificates curl unzip git
git status
sudo install -m 0755 -d /etc/apt/keyrings
exit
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
exit
docker run hello-world
curl -4 https://ifconfig.me
exit
ls
unzip second-summit.zip
ls -a
cd /home/luke
ls-a
ls -a
cd .cache
ls -a
cd //
cd ..
exit
unzip second-summit.zip
cd second-summit
cp .env.example .env
nano .env
chmod 600 .env
docker compse up -d --build
docker compse up --build
docker compose version
docker compose up -d --build
sleep 10
curl http://localhost:8080/health
nano .env
curl http://localhost:8080/health
docker compose up -d
sleep 10
curl http://localhost:8080/health
exit
cd second-summit
ls
cd app
ls
nano db.py
cd templates
ls
nano about.html
nano item.html
exit
docker status
docker --help
docker start
docker start second-summiut
docker start second-summit
docker inspect
docker inspect --help
docker container ls
exit
git status
git init -b main
git add .
git status
git commit -m "Second Summit website creation 1.0.0"
git config --global user.email "zimm0414@vandals.uidaho.edu"
git config --global user.name "Luke Zimmer"
git commit -m "Second Summit website creation 1.0.0"
git remote add origin https://github.com/zimm0414/second-summit.git
git push -u origin main
git remote add origin https://github.com/lukejzimm/second-summit.git
git remote remove origin https://github.com/lukejzimm/second-summit.git
git remote add origin https://github.com/lukejzimm/second-summit.git
git remote remove origin
git remote add origin https://github.com/lukejzimm/second-summit.git
git push -u origin main
exit
