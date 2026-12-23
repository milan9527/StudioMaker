"""Run a command without network access: python sandbox.py <command> [args...]

Model-written scene code runs in Blender's full Python. realistic.check_script restricts what it can say; this
is the second layer: a seccomp filter, inherited by every child and impossible to remove, that denies every
socket except local ones (CUDA needs those to start) and access to other processes. The caller also passes an
environment without AWS settings.
"""
import ctypes
import os
import platform
import struct
import sys

# architecture id, socket(), and calls denied outright: ptrace, process_vm_readv, process_vm_writev, io_uring_setup
ARCH = {"aarch64": (0xC00000B7, 198, (117, 270, 271, 425)), "x86_64": (0xC000003E, 41, (101, 310, 311, 425))}
AF_UNIX = 1
X32_CALLS = 0x40000000                       # alternative numbering on x86_64 that would bypass the list
PR_SET_NO_NEW_PRIVS, PR_SET_SECCOMP, SECCOMP_MODE_FILTER = 38, 22, 2
LOAD, JUMP_EQUAL, JUMP_AT_LEAST, RETURN = 0x20, 0x15, 0x35, 0x06
ALLOW, DENY, KILL = 0x7FFF0000, 0x00050001, 0x80000000     # DENY = fail with EPERM


def deny_network() -> None:
    arch, socket_call, denied = ARCH[platform.machine()]
    # Steps are (code, jump if true, jump if false, value). Offsets into struct seccomp_data: 0 = call number,
    # 4 = architecture, 16 = first argument.
    checks = [(JUMP_AT_LEAST, X32_CALLS)] + [(JUMP_EQUAL, number) for number in denied]
    program = [(LOAD, 0, 0, 4), (JUMP_EQUAL, 1, 0, arch), (RETURN, 0, 0, KILL), (LOAD, 0, 0, 0)]
    program += [(code, len(checks) - index + 3, 0, value) for index, (code, value) in enumerate(checks)]   # -> DENY
    program += [(JUMP_EQUAL, 0, 2, socket_call), (LOAD, 0, 0, 16), (JUMP_EQUAL, 0, 1, AF_UNIX),
                (RETURN, 0, 0, ALLOW), (RETURN, 0, 0, DENY)]
    code = ctypes.create_string_buffer(b"".join(struct.pack("HBBI", *step) for step in program))

    class Program(ctypes.Structure):
        _fields_ = [("length", ctypes.c_ushort), ("filter", ctypes.c_void_p)]

    libc = ctypes.CDLL(None, use_errno=True)
    libc.prctl.argtypes = [ctypes.c_int] + [ctypes.c_ulong] * 4
    fprog = Program(len(program), ctypes.addressof(code))
    for args in ((PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0), (PR_SET_SECCOMP, SECCOMP_MODE_FILTER, ctypes.addressof(fprog), 0, 0)):
        if libc.prctl(*args):
            raise OSError(ctypes.get_errno(), "could not sandbox the renderer")


if __name__ == "__main__":
    deny_network()
    os.execvp(sys.argv[1], sys.argv[1:])
