#!/bin/zsh
# Launch the local exercise from Finder or Terminal.
cd "${0:A:h}" || exit 1
base='http://127.0.0.1:8000'
response_desk="$base/#control"

traumalink_ready() {
  /usr/bin/curl --noproxy '*' -fs --max-time 1 "$base/api/health" |
    /usr/bin/grep -q '"mode":"local_exercise"'
}

if traumalink_ready; then
  /usr/bin/open "$response_desk"
  exit $?
fi

if [[ ! -x .venv/bin/python ]]; then
  print 'The project environment is missing. See README.md for setup.'
  exit 1
fi

print "TraumaLink exercise • $response_desk"
print 'Leave this window open. Press Control-C here to stop TraumaLink.'
server_shell=$$
(
  for attempt in {1..60}; do
    kill -0 "$server_shell" 2>/dev/null || exit 1
    if traumalink_ready; then
      /usr/bin/open "$response_desk"
      exit $?
    fi
    /bin/sleep 0.25
  done
  print "The server is taking longer than expected. Open $response_desk when ready."
) &
exec .venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
