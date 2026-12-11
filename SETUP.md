# Set up VideoPick Agent

## A. Prerequisites

Install Git, Docker Desktop (or Docker Engine with the Compose plugin on Linux), Node.js 20.19 or later, and Python 3.11 or later. Start Docker. Verify the tools in a terminal.

```sh
git --version
docker --version
docker compose version
docker info
node --version
npm --version
python3 --version
```

## B. Get the API keys

You need a YouTube key for searches. A model key is optional because VideoPick can rank results using metadata. To use a free model, verify the model ID and your account's current free quota before enabling it. Defaults leave Gemini, Groq, and NVIDIA model IDs blank so you can select models available to your account.

### 1. YouTube Data API v3

1. Open [Google Cloud Console](https://console.cloud.google.com/). Use the project selector, choose **New Project**, name it, and select the new project.
2. Open the [YouTube Data API v3 library page](https://console.cloud.google.com/apis/library/youtube.googleapis.com) and choose **Enable**.
3. Go to [APIs & Services → Credentials](https://console.cloud.google.com/apis/credentials), choose **Create credentials → API key**, and open the created key.
4. Under **API restrictions**, choose **Restrict key**, select **YouTube Data API v3**, and save. Copy the key into `YOUTUBE_API_KEY` in the next section. [Google Cloud key documentation](https://docs.cloud.google.com/docs/authentication/api-keys)

### 2. Gemini

Open [Google AI Studio → API keys](https://aistudio.google.com/apikey) through **Get API key**. Choose **Create API key** and select the project. Set `GEMINI_API_KEY` and copy a free-tier model ID into `GEMINI_MODEL`. Check the current catalog and pricing. [Gemini models](https://aistudio.google.com/docs/models) · [Gemini pricing](https://aistudio.google.com/docs/pricing)

### 3. Groq

Open [Groq Console → API Keys](https://console.groq.com/keys), choose **Create API Key**, and copy it to `GROQ_API_KEY`. Copy a chat model ID into `GROQ_MODEL` after checking your available quota. [Groq models](https://console.groq.com/docs/models) · [Groq rate limits](https://console.groq.com/docs/rate-limits)

### 4. NVIDIA NIM

Open [NVIDIA Build](https://build.nvidia.com/explore/discover), choose a hosted chat model with an OpenAI-compatible sample, and click **Get API Key** or the key generation control in **API**. Set `NVIDIA_API_KEY` and copy the exact model ID shown in the sample into `NVIDIA_MODEL`. Check your account's available credits and model access before enabling it. [NVIDIA NIM API reference](https://docs.api.nvidia.com/nim/reference)

### 5. OpenAI (optional, paid)

Open [OpenAI Platform billing](https://platform.openai.com/settings/organization/billing/overview), add a payment method and purchase a small prepaid balance if you want this provider. Generate a key under [API keys](https://platform.openai.com/api-keys). Set `OPENAI_API_KEY`, verify `OPENAI_MODEL`, and change `OPENAI_ENABLED` to `true`. Leave it `false` to skip paid OpenAI calls. ChatGPT Plus does not include API access. [OpenAI models](https://platform.openai.com/docs/models) · [API billing](https://help.openai.com/en/articles/9039756-managing-billing-for-chatgpt-and-the-api-platform)

### 6. MongoDB

Compose provides local MongoDB without a key. To use the cloud, create a [MongoDB Atlas project](https://cloud.mongodb.com/), choose **Database → Create → Free (M0)**, create a database user, and configure **Network Access** for your services. Choose **Connect → Drivers** and put the connection string in `MONGODB_URI`. Include `/videopick` before the URI's query parameters so both services use the same database. [Atlas Free cluster setup](https://www.mongodb.com/docs/atlas/tutorial/deploy-free-tier-cluster/)

## C. Put the keys in the root environment file

From the repository root, run:

```sh
cp .env.example .env
git check-ignore .env
```

The last command should print `.env`. Open `.env` in a text editor, paste your keys next to their names, and save it. Here is an example using a fake value:

```dotenv
YOUTUBE_API_KEY=your_key_here
```

Keep your `.env` private. Never paste keys into chats, issues, screenshots, or commits. Keep unconfigured provider keys blank.

## D. Run locally

```sh
docker compose up --build
```

- [Web app](http://localhost:5173)
- [API health](http://localhost:4000/api/health)
- [Agent health](http://localhost:8000/health)
- [Jenkins](http://localhost:8080)

For native development, point the root `.env` at a MongoDB instance reachable from your host, such as `mongodb://localhost:27017/videopick`, and set `AGENT_URL=http://localhost:8000`. Run `.venv/bin/python -m uvicorn app.main:app` inside `agent/` after installing its dependencies, and `npm run dev` in each of `api/` and `web/` in separate terminals.

If another app uses ports 4000 or 5173, add these values to `.env` before building. Replace the existing `VITE_API_URL` and `CORS_ORIGIN` entries.

```dotenv
API_HOST_PORT=4001
WEB_HOST_PORT=5174
VITE_API_URL=http://localhost:4001
CORS_ORIGIN=http://localhost:5174
```

With these settings, open `http://localhost:5174` and check `http://localhost:4001/api/health`.

## E. First Jenkins setup

Retrieve the password locally. Keep it private.

```sh
docker compose exec jenkins cat /var/jenkins_home/secrets/initialAdminPassword
```

1. Open [Jenkins](http://localhost:8080), enter the initial password, and choose **Install suggested plugins**.
2. Create an admin user. Use `admin` as the username if you want to follow the template's suggested `JENKINS_ADMIN_USER`. Jenkins creates this user in its UI.
3. Choose **New Item**, enter a name such as `VideoPick Agent`, and choose **Pipeline**.
4. In **Pipeline**, choose **Pipeline script from SCM → Git**. Enter repository URL `https://github.com/DHAYALANKANIAPPAN/YouTube_Agent.git`, branch specifier `*/main`, and script path `Jenkinsfile`. Save.
5. After you push the commits in section G, click **Build Now** and open **Console Output**. The SCM job can only build commits it can fetch. Localhost cannot receive GitHub webhooks without a tunnel. This project uses manual builds.
6. For optional live evals, bind `YOUTUBE_API_KEY` in your Jenkins environment and set `EVAL_AGENT_URL` to a configured agent reachable from Jenkins, such as `http://agent:8000` on the same Compose network. Model and YouTube credentials for requests must already be configured on that agent. The pipeline skips live evals when either Jenkins setting is absent.

## F. Run tests and evals locally

From the repository root on Linux or macOS:

```sh
(cd agent && python3 -m venv .venv && .venv/bin/python -m pip install -r requirements.txt && .venv/bin/python -m pytest)
(cd api && npm ci && npm test && npm run build)
(cd web && npm ci && npm run lint && npm run build)
```

For live evaluations, label the dataset, raise `DAILY_SEARCH_CAP` enough to cover your dataset and today's usage, and restart the agent. Run:

```sh
python3 evals/run_evals.py --url http://localhost:8000
```

See the [evaluation guide](evals/README.md).

## G. Push the code to GitHub

Run the push yourself from the clone. Check that `origin` is the intended repository.

```sh
git remote -v
git push -u origin main
```

For an HTTPS sign-in prompt, enter your GitHub username and use a [personal access token](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens) with write access to the repository contents in the password field. GitHub does not accept your account password for HTTPS Git.

If you prefer [GitHub CLI](https://cli.github.com/manual/gh_auth_login), install it and run:

```sh
gh auth login --hostname github.com --git-protocol https --web
gh auth setup-git
git push -u origin main
```

## H. Deploy for free (optional)

1. Create the Atlas Free cluster from section B. Configure its database user and network access for Render.
2. On Render, create two Docker Web Services from the Git repository. Set root directories to `agent` and `api` respectively. For the agent, add `MONGODB_URI`, `YOUTUBE_API_KEY`, and any model settings in the environment dashboard. For the API, add `MONGODB_URI`, `AGENT_URL` pointing to the deployed agent, and `CORS_ORIGIN` matching the Vercel origin. Health check paths are `/health` and `/api/health`. Render supplies `PORT`. Free services can sleep when idle. [Render free service terms](https://render.com/docs/free)
3. On Vercel, import the repository, select Vite, set root directory to `web`, use `npm run build`, and set the output directory to `dist`. Add `VITE_API_URL` with the deployed Express origin and redeploy after changing it. [Vercel Git deployment](https://vercel.com/docs/git)

Keep environment variables in the host dashboards. This showcase has shared history and no authentication. Use demo queries when publishing an instance.

## I. Troubleshooting

- **429 errors**. Check provider status. For a minute limit, wait briefly. If the daily cap or YouTube quota is exhausted, try a cached query or wait for the daily reset. Provider cooldowns are shown in the status panel.
- **Empty YouTube results**. Try fewer terms or a broader topic. Check that the API is enabled and that the key is restricted to the correct API. The agent filters short videos and usually filters videos over 10 years old.
- **Mongo connection refused**. Run `docker compose ps` and `docker compose logs mongo`. Use `mongo` as the hostname within Compose and `localhost` for a MongoDB port exposed to your host. With Atlas, check database credentials and network access.
- **Port already in use**. Check which process owns the port and stop it if appropriate, or choose alternate ports as shown in section D.
- **Jenkins password not found**. Check `docker compose ps jenkins` and `docker compose logs jenkins` and wait for initial startup. If setup already completed, sign in with the admin account created during setup.
