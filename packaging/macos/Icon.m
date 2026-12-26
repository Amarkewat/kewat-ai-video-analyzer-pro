#import <Cocoa/Cocoa.h>

int main(int argc, const char *argv[]) {
    @autoreleasepool {
        NSString *dir = [NSString stringWithUTF8String:argv[1]];
        [[NSFileManager defaultManager] createDirectoryAtPath:dir withIntermediateDirectories:YES attributes:nil error:nil];
        for (NSNumber *size in @[@16, @32, @128, @256, @512]) {
            for (int multiple = 1; multiple <= 2; multiple++) {
                NSInteger n = size.integerValue * multiple;
                NSBitmapImageRep *rep = [[NSBitmapImageRep alloc] initWithBitmapDataPlanes:NULL pixelsWide:n pixelsHigh:n bitsPerSample:8 samplesPerPixel:4 hasAlpha:YES isPlanar:NO colorSpaceName:NSDeviceRGBColorSpace bytesPerRow:0 bitsPerPixel:0];
                [NSGraphicsContext saveGraphicsState];
                NSGraphicsContext.currentContext = [NSGraphicsContext graphicsContextWithBitmapImageRep:rep];
                NSAffineTransform *scale = [NSAffineTransform transform];
                [scale scaleBy:n/1024.0];
                [scale concat];
                NSBezierPath *tile = [NSBezierPath bezierPathWithRoundedRect:NSMakeRect(94,94,836,836) xRadius:190 yRadius:190];
                NSGradient *grad = [[NSGradient alloc] initWithStartingColor:[NSColor colorWithSRGBRed:0.52 green:0.98 blue:0.83 alpha:1] endingColor:[NSColor colorWithSRGBRed:0.11 green:0.77 blue:0.68 alpha:1]];
                [grad drawInBezierPath:tile angle:-70];
                [[NSColor colorWithWhite:1 alpha:0.45] setStroke];
                tile.lineWidth=6; [tile stroke];
                [[NSColor colorWithSRGBRed:0.03 green:0.135 blue:0.16 alpha:1] setFill];
                [[NSBezierPath bezierPathWithRoundedRect:NSMakeRect(295,276,109,472) xRadius:9 yRadius:9] fill];
                NSBezierPath *k=[NSBezierPath bezierPath];
                [k moveToPoint:NSMakePoint(418,513)];
                [k lineToPoint:NSMakePoint(615,748)];
                [k lineToPoint:NSMakePoint(751,748)];
                [k lineToPoint:NSMakePoint(549,516)];
                [k lineToPoint:NSMakePoint(761,276)];
                [k lineToPoint:NSMakePoint(616,276)];
                [k closePath]; [k fill];
                NSBezierPath *play = [NSBezierPath bezierPath];
                [play moveToPoint:NSMakePoint(638,579)];
                [play lineToPoint:NSMakePoint(638,453)];
                [play lineToPoint:NSMakePoint(741,516)];
                [play closePath]; [play fill];
                [NSGraphicsContext restoreGraphicsState];
                NSString *name=[NSString stringWithFormat:@"icon_%@x%@%@.png",size,size,multiple==1?@"":@"@2x"];
                if (![[rep representationUsingType:NSBitmapImageFileTypePNG properties:@{}] writeToFile:[dir stringByAppendingPathComponent:name] atomically:YES]) return 1;
            }
        }
    }
    return 0;
}
