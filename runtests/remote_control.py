"""remote_control utilities for running command on remote hosts"""
# pylint: disable=global-variable-not-assigned
# pylint: disable=global-statement
import sys
import subprocess
import time

# exteral global variables
client_ip = None
host_username = "testshell"
host_key_file = "/usr/lib/runtests/test_shell.key"
logfile = None
verbosity = 0
# Older SSH clients do not recognize WarnWeakCrypto.
ssh_options = "-o StrictHostKeyChecking=no -o ConnectTimeout=300 -o ConnectionAttempts=15 -o IgnoreUnknown=WarnWeakCrypto -o WarnWeakCrypto=no"
quick_tests_only = False
interface_external = 0
hostname = None

__orig_stdout = None
__orig_stderr = None

# set the key file permissions correctly just in case
subprocess.call("chmod 600 %s" % host_key_file, shell=True)

def __redirect_output(logf):
    global __orig_stderr, __orig_stdout
    __orig_stdout = sys.stdout
    __orig_stderr = sys.stderr
    sys.stdout = logf
    sys.stderr = logf

def __restore_output():
    global __orig_stderr, __orig_stdout
    sys.stdout = __orig_stdout
    sys.stderr = __orig_stderr

def __log(message):
    """Log safely even when the runner supplies a non-UTF-8 stream."""
    encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
    message = message.encode(encoding, errors="backslashreplace").decode(encoding)
    print(message)

def run_command(command, host=None, stdout=False, nowait=False):
    """runs a given command on the specified host (or the default client IP if host = None)
    returns the exit code of the command
    if stdout=True returns the merged remote stdout and stderr (not SSH diagnostics)
    if nowait=True returns the initial output if stdout=True, 0 otherwise"""
    global client_ip, host_username, host_key_file, ssh_options, logfile, verbosity
    if host is None:
        host = client_ip

    if logfile != None:
        __redirect_output(logfile)

    result = 1
    try:
        # Merge stderr on the remote host, before SSH adds its own diagnostics.
        # Group the whole command so pipelines, compound commands and trailing
        # comments keep working. Retain the existing local shell quoting rules.
        remote_command = "{\n%s\n} 2>&1" % command
        ssh_command = "ssh %s -i %s %s@%s \"%s\"" % (ssh_options, host_key_file, host_username, host, remote_command)
        # if verbosity > 1:
        #   print("\nSSH cmd : %s" % ssh_command)
        if verbosity > 0:
            __log("\nClient  : %s" % host)
            __log("Command : %s" % command)
            sys.stdout.flush()
        if nowait:
            ssh_command += " & " # don't wait for process to complete
        proc = subprocess.Popen(ssh_command, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

        # Allow background commands time to start.
        if nowait:
            time.sleep(1)
            if not stdout:
                return 0

        output_bytes, error_bytes = proc.communicate()
        result = proc.returncode
        output = output_bytes.strip().decode("utf-8", errors="ignore")
        diagnostics = error_bytes.strip().decode("utf-8", errors="ignore")

        __log("Result  : %i" % result)
        __log("Output  : %s" % output)
        if diagnostics:
            __log("SSH stderr: %s" % diagnostics)
        sys.stdout.flush()
        if stdout:
            return output
        return result
    finally:
        if logfile != None:
            __restore_output()

def is_online(tries=5, host=None):
    """Checks if the remote control host is online"""
    results = -1
    while tries > 0 and results != 0:
        results = run_command("wget -q -O /dev/null -4 -t 2 --timeout=5 http://test.untangle.com/", host=host)
        if results != 0:
            # check DNS and pings if offline
            run_command("host test.untangle.com", host=host)
            run_command("ping -c 1 test.untangle.com", host=host)
        tries -= 1
    return results

def get_hostname():
    """get the hostname for the remote control host"""
    global hostname
    if hostname != None:
        return hostname
    hostname = run_command("hostname -s", stdout=True)
    return hostname
