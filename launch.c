#include <Python.h>
#include <libgen.h>
#include <limits.h>
#include <mach-o/dyld.h>
#include <stdio.h>

int main(void) {
    char executable[PATH_MAX];
    uint32_t size = sizeof(executable);
    if (_NSGetExecutablePath(executable, &size) != 0) {
        return 1;
    }

    char script[PATH_MAX];
    int length = snprintf(script, sizeof(script), "%s/../Resources/gui.py", dirname(executable));
    if (length < 0 || length >= (int)sizeof(script)) {
        return 1;
    }

    // Keep the Tkinter code in this app's process so macOS can identify the app.
    char *args[] = {"/usr/local/bin/python3", "-B", script, NULL};
    return Py_BytesMain(3, args);
}
