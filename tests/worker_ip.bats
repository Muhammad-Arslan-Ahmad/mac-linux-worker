#!/usr/bin/env bats
# worker-ip: fingerprint() must return the SHA256:... token from `ssh-keygen -l -F worker`
# (issue #6), and compare equal to what the scan side reads from `ssh-keygen -lf -`.

FP="SHA256:34F4iiFbb76URcmot5h98QMsl6c+i/ynXIKWEyVUM9Q"
RSA_FP="SHA256:qrOhHHEtxjbxx/ey6HQDKzJakN5keoLMm0NZpGkmUsI"

setup() {
  WIP="$BATS_TEST_TMPDIR/wip"; mkdir -p "$WIP"
  printf 'Host worker\n  HostName 192.0.2.30\n' > "$WIP/config"
  cat > "$WIP/ssh-keygen" <<STUB
#!/usr/bin/env bash
if [ "\$1" = "-l" ] && [ "\$2" = "-F" ]; then
  cat "$WIP/known"
else
  echo "256 $FP 192.0.2.30 (ED25519)"
fi
STUB
  printf '#!/usr/bin/env bash\necho "192.0.2.30 ssh-ed25519 AAAA"\n' > "$WIP/ssh-keyscan"
  chmod +x "$WIP/ssh-keygen" "$WIP/ssh-keyscan"
  export PATH="$WIP:$PATH" WORKER_SSH_CONFIG="$WIP/config" MLW_CONF_DIR="$WIP/conf"
  unset WORKER_FP
  WORKER_IP="$BATS_TEST_DIRNAME/../bin/worker-ip"
}

@test "find matches the saved key when ssh-keygen -F prints: host TYPE FINGERPRINT" {
  printf '# Host worker found: line 5\nworker ED25519 %s\nworker RSA %s\n' "$FP" "$RSA_FP" > "$WIP/known"
  run "$WORKER_IP" find
  [ "$status" -eq 0 ]
  [ "$output" = "192.0.2.30" ]
}

@test "find prefers the ED25519 line when RSA comes first" {
  printf '# Host worker found: line 5\nworker RSA %s\nworker ED25519 %s\n' "$RSA_FP" "$FP" > "$WIP/known"
  run "$WORKER_IP" find
  [ "$status" -eq 0 ]
  [ "$output" = "192.0.2.30" ]
}

@test "find copes with the column order bits FINGERPRINT host (TYPE)" {
  printf '# Host worker found: line 5\n256 %s worker (ED25519)\n' "$FP" > "$WIP/known"
  run "$WORKER_IP" find
  [ "$status" -eq 0 ]
  [ "$output" = "192.0.2.30" ]
}

@test "find dies clearly when known_hosts has no ED25519 fingerprint" {
  : > "$WIP/known"
  run "$WORKER_IP" find
  [ "$status" -ne 0 ]
  [[ "$output" == *"no saved fingerprint"* ]]
}

@test "find rejects a WORKER_FP that is not a SHA256: fingerprint" {
  WORKER_FP=ED25519 run "$WORKER_IP" find
  [ "$status" -ne 0 ]
  [[ "$output" == *"does not start with SHA256:"* ]]
}
