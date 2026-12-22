# A throwaway "worker" for the tests: Ubuntu with SSH, git, tmux and python3, one user, key login only.
FROM ubuntu:24.04
RUN apt-get update -qq \
 && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends openssh-server git tmux procps python3 ca-certificates >/dev/null \
 && rm -rf /var/lib/apt/lists/* \
 && mkdir -p /run/sshd \
 && useradd -m -s /bin/bash tester \
 && mkdir -p /home/tester/.ssh /home/tester/repos /home/tester/jobs \
 && printf 'PasswordAuthentication no\nPermitRootLogin no\n' > /etc/ssh/sshd_config.d/00-test.conf
COPY key.pub /home/tester/.ssh/authorized_keys
RUN chown -R tester:tester /home/tester && chmod 700 /home/tester/.ssh && chmod 600 /home/tester/.ssh/authorized_keys
EXPOSE 22
CMD ["/usr/sbin/sshd", "-D", "-e"]
