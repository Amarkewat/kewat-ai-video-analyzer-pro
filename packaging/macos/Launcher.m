#import <Cocoa/Cocoa.h>
#import <sys/stat.h>

static NSString *const title = @"Kewat AI Video Analyzer Pro";

@interface Launcher : NSObject <NSApplicationDelegate>
@property(strong) NSStatusItem *status;
@property(strong) NSMenuItem *openItem;
@property(strong) NSTask *process;
@property(strong) NSTimer *timer;
@property(strong) NSDate *started;
@property(copy) NSString *support;
@property(copy) NSString *resources;
@property(strong) NSURL *dashboard;
@property BOOL silent;
@property BOOL quitting;
@end

@implementation Launcher
- (void)alert:(NSString *)msg {
    if (self.silent) { NSLog(@"%@", msg); return; }
    NSAlert *box = [NSAlert new];
    box.messageText = title;
    box.informativeText = msg;
    [box addButtonWithTitle:@"OK"];
    [NSApp activate];
    [box runModal];
}
- (void)openDashboard:(id)sender {
    if (self.dashboard && !self.silent) {
        if (![NSWorkspace.sharedWorkspace openURL:self.dashboard]) {
            [self alert:[NSString stringWithFormat:@"Open this local address in your browser:\n%@", self.dashboard.absoluteString]];
        }
    }
}
- (void)showGuide:(id)sender {
    [NSWorkspace.sharedWorkspace openURL:[NSURL fileURLWithPath:[self.resources stringByAppendingPathComponent:@"User Guide.pdf"]]];
}
- (void)showHelp:(id)sender {
    [NSWorkspace.sharedWorkspace openURL:[NSURL fileURLWithPath:[self.resources stringByAppendingPathComponent:@"Read Me.txt"]]];
}
- (void)showLibrary:(id)sender {
    [NSWorkspace.sharedWorkspace openURL:[NSURL fileURLWithPath:self.support isDirectory:YES]];
}
- (void)quit:(id)sender {
    NSAlert *box = [NSAlert new];
    box.messageText = @"Quit Kewat AI?";
    box.informativeText = @"The local website will stop. If an analysis, download or backup is running, wait for it to finish first.";
    [box addButtonWithTitle:@"Keep Running"];
    [box addButtonWithTitle:@"Quit"];
    [NSApp activate];
    if ([box runModal] == NSAlertSecondButtonReturn) [NSApp terminate:nil];
}
- (NSMenuItem *)add:(NSString *)text action:(SEL)action {
    NSMenuItem *item = [self.status.menu addItemWithTitle:text action:action keyEquivalent:@""];
    item.target = self;
    return item;
}
- (NSURL *)endpoint {
    NSString *path = [self.support stringByAppendingPathComponent:@"dashboard.url"];
    NSString *s = [NSString stringWithContentsOfFile:path encoding:NSUTF8StringEncoding error:nil];
    if (!s || [s rangeOfString:@"^http://127[.]0[.]0[.]1:[0-9]{1,5}/$" options:NSRegularExpressionSearch].location == NSNotFound) return nil;
    return [NSURL URLWithString:s];
}
- (void)tick:(NSTimer *)sender {
    if (self.quitting) return;
    if (!self.process.running) {
        [self.timer invalidate];
        if (self.process.terminationStatus == 75 && [self endpoint]) {
            self.dashboard = [self endpoint];
            [self openDashboard:nil];
        } else if (self.process.terminationStatus != 0) {
            [self alert:[NSString stringWithFormat:@"The local service stopped. See %@/server.log for details.", self.support]];
        }
        [NSApp terminate:nil];
        return;
    }
    if (self.dashboard) return;
    NSString *path = [self.support stringByAppendingPathComponent:@"dashboard.url"];
    NSDate *modified = [NSFileManager.defaultManager attributesOfItemAtPath:path error:nil].fileModificationDate;
    if (modified && [modified compare:self.started] != NSOrderedAscending) {
        self.dashboard = [self endpoint];
        if (self.dashboard) {
            self.openItem.title = @"Open Dashboard";
            self.openItem.enabled = YES;
            self.status.button.toolTip = title;
            [self openDashboard:nil];
            return;
        }
    }
    if (self.started.timeIntervalSinceNow < -90) {
        [self.timer invalidate];
        [self alert:[NSString stringWithFormat:@"The website did not finish starting. Check the log at %@/server.log.", self.support]];
        [NSApp terminate:nil];
    }
}
- (BOOL)applicationShouldHandleReopen:(NSApplication *)app hasVisibleWindows:(BOOL)visible {
    [self openDashboard:nil];
    return YES;
}
- (void)applicationDidFinishLaunching:(NSNotification *)notification {
    umask(0077);
    NSFileManager *fm = NSFileManager.defaultManager;
    NSDictionary *env = NSProcessInfo.processInfo.environment;
    self.silent = [env[@"KEWAT_OPEN"] isEqualToString:@"0"];
    self.resources = NSBundle.mainBundle.resourcePath;
    NSString *library = [NSSearchPathForDirectoriesInDomains(NSApplicationSupportDirectory, NSUserDomainMask, YES) firstObject];
    self.support = env[@"KEWAT_SUPPORT_DIR"] ?: [library stringByAppendingPathComponent:title];
    NSError *error = nil;
    if (![fm createDirectoryAtPath:self.support withIntermediateDirectories:YES attributes:nil error:&error]) {
        [self alert:error.localizedDescription]; [NSApp terminate:nil]; return;
    }
    self.status = [NSStatusBar.systemStatusBar statusItemWithLength:NSSquareStatusItemLength];
    NSImage *icon = [NSApp.applicationIconImage copy];
    icon.size = NSMakeSize(21, 21);
    self.status.button.image = icon;
    self.status.button.toolTip = @"Starting Kewat AI…";
    NSMenu *menu = [[NSMenu alloc] initWithTitle:title];
    menu.autoenablesItems = NO;
    self.status.menu = menu;
    [self add:title action:nil].enabled = NO;
    self.openItem = [self add:@"Starting server…" action:@selector(openDashboard:)];
    self.openItem.enabled = NO;
    [menu addItem:NSMenuItem.separatorItem];
    [self add:@"Mac App Instructions" action:@selector(showHelp:)];
    [self add:@"Hindi User Guide" action:@selector(showGuide:)];
    [self add:@"Show Library in Finder" action:@selector(showLibrary:)];
    [menu addItem:NSMenuItem.separatorItem];
    [self add:@"Quit Kewat AI…" action:@selector(quit:)];
    NSString *runtime = [self.resources stringByAppendingPathComponent:@"runtime"];
    NSString *site = [self.resources stringByAppendingPathComponent:@"web"];
    NSString *log = [self.support stringByAppendingPathComponent:@"server.log"];
    NSString *old = [log stringByAppendingString:@".previous"];
    if ([fm fileExistsAtPath:log]) {
        [fm removeItemAtPath:old error:nil];
        [fm moveItemAtPath:log toPath:old error:nil];
    }
    [fm createFileAtPath:log contents:nil attributes:nil];
    NSFileHandle *handle = [NSFileHandle fileHandleForWritingAtPath:log];
    self.process = [NSTask new];
    self.process.executableURL = [NSURL fileURLWithPath:[runtime stringByAppendingPathComponent:@"bin/python3.13"]];
    self.process.currentDirectoryURL = [NSURL fileURLWithPath:site isDirectory:YES];
    self.process.arguments = @[@"-B", @"-s", @"-P", @"-m", @"mac_server"];
    self.process.standardOutput = handle;
    self.process.standardError = handle;
    self.process.standardInput = NSFileHandle.fileHandleWithNullDevice;
    self.process.environment = @{
        @"HOME": NSHomeDirectory(), @"USER": NSUserName(), @"TMPDIR": NSTemporaryDirectory(), @"LANG": @"en_US.UTF-8",
        @"PATH": [runtime stringByAppendingString:@"/bin:/usr/bin:/bin:/usr/sbin:/sbin:/opt/homebrew/bin:/usr/local/bin"],
        @"PYTHONPATH":site, @"PYTHONHOME":runtime, @"PYTHONDONTWRITEBYTECODE":@"1",
        @"PYTHONNOUSERSITE":@"1", @"PYTHONSAFEPATH":@"1", @"PYTHONUTF8":@"1",
        @"KEWAT_MAC_APP":@"1",
        @"KEWAT_DATA":[self.support stringByAppendingPathComponent:@"data"],
        @"KEWAT_MODELS":[self.support stringByAppendingPathComponent:@"models"],
        @"XDG_CACHE_HOME":[self.support stringByAppendingPathComponent:@"cache"],
        @"NUMBA_CACHE_DIR":[self.support stringByAppendingPathComponent:@"cache/numba"],
        @"FONTCONFIG_FILE":[runtime stringByAppendingPathComponent:@"fonts.conf"],
        @"DENO_NO_UPDATE_CHECK":@"1",
        @"SSL_CERT_FILE":[runtime stringByAppendingPathComponent:@"lib/python3.13/site-packages/certifi/cacert.pem"]
    };
    self.started = [NSDate date];
    if (![self.process launchAndReturnError:&error]) {
        [self alert:error.localizedDescription]; [NSApp terminate:nil]; return;
    }
    self.timer = [NSTimer scheduledTimerWithTimeInterval:0.4 target:self selector:@selector(tick:) userInfo:nil repeats:YES];
}
- (void)applicationWillTerminate:(NSNotification *)notification {
    self.quitting = YES;
    [self.timer invalidate];
    if (self.process.running) {
        [self.process terminate];
        NSDate *limit = [NSDate dateWithTimeIntervalSinceNow:9];
        while (self.process.running && limit.timeIntervalSinceNow > 0) [NSThread sleepForTimeInterval:0.1];
    }
}
@end

int main(int argc, const char *argv[]) {
    @autoreleasepool {
        NSApplication *app = NSApplication.sharedApplication;
        Launcher *delegate = [Launcher new];
        app.delegate = delegate;
        [app run];
    }
    return 0;
}
