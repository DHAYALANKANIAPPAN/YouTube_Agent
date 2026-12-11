pipeline {
    agent any

    options {
        disableConcurrentBuilds()
        timeout(time: 30, unit: 'MINUTES')
    }

    stages {
        stage('Install') {
            steps {
                dir('agent') {
                    sh 'python3 -m venv .venv && .venv/bin/pip install -r requirements.txt'
                }
                dir('api') {
                    sh 'npm ci'
                }
                dir('web') {
                    sh 'npm ci'
                }
            }
        }
        stage('Agent tests') {
            steps {
                dir('agent') {
                    sh '.venv/bin/python -m pytest'
                }
            }
        }
        stage('API tests') {
            steps {
                dir('api') {
                    sh 'npm test && npm run build'
                }
            }
        }
        stage('Web') {
            steps {
                dir('web') {
                    sh 'npm run lint && npm run build'
                }
            }
        }
        stage('Evals') {
            steps {
                sh '''
                    set +x
                    if [ -z "${YOUTUBE_API_KEY:-}" ] || [ -z "${EVAL_AGENT_URL:-}" ]; then
                        echo "Skipping live evals. Bind a YouTube key and set EVAL_AGENT_URL to opt in."
                    else
                        agent/.venv/bin/python evals/run_evals.py --url "$EVAL_AGENT_URL"
                    fi
                '''
            }
        }
    }
}
