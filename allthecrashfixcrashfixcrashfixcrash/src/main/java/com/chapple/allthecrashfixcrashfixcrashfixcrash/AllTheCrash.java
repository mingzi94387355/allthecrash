package com.chapple.allthecrashfixcrashfixcrashfixcrash;

import com.mojang.logging.LogUtils;
import java.net.URI;
import java.util.Locale;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.fml.ModContainer;
import net.neoforged.fml.ModList;
import net.neoforged.fml.common.Mod;
import net.neoforged.fml.event.lifecycle.FMLLoadCompleteEvent;
import net.neoforged.fml.loading.FMLLoader;
import org.slf4j.Logger;

/**
 * allthecrashfixcrashfixcrashfixcrash - chain level 6 (crash).
 *
 * Even levels crash the client when they are the highest installed chain mod,
 * odd levels "fix" that crash. Every level defers to the next level when it is
 * installed. A crash opens the browser and throws, so the crash report screen
 * appears as well.
 */
@Mod(AllTheCrash.MOD_ID)
public final class AllTheCrash {
    public static final String MOD_ID = "allthecrashfixcrashfixcrashfixcrash";
    public static final int LEVEL = 6;
    /** The id of the level above this one, or null on the highest level. */
    public static final String NEXT_ID = "allthecrashfixcrashfixcrashfixcrashfix";
    public static final boolean CRASH_TYPE = true;
    public static final String RICKROLL_URL = "https://www.bilibili.com/video/BV1GJ411x7h7/";

    private static final Logger LOGGER = LogUtils.getLogger();

    // Every chain mod that is part of this build. They do not count as
    // "other mods" for the level-0 "loading any mod crashes" check.
    private static final String[] CHAIN_IDS = new String[] {"allthecrash", "allthecrashfix", "allthecrashfixcrash", "allthecrashfixcrashfix", "allthecrashfixcrashfixcrash", "allthecrashfixcrashfixcrashfix", "allthecrashfixcrashfixcrashfixcrash", "allthecrashfixcrashfixcrashfixcrashfix", "supercrash", "supercrashfix"};

    public AllTheCrash(IEventBus modEventBus, ModContainer modContainer) {
        modEventBus.addListener(this::onLoadComplete);
    }

    private void onLoadComplete(final FMLLoadCompleteEvent event) {
        if (FMLLoader.getDist() != Dist.CLIENT) {
            return;
        }

        if (NEXT_ID != null && ModList.get().isLoaded(NEXT_ID)) {
            LOGGER.info("[allthecrash] {} \u9000\u907f\uff0c\u7531 {} \u51b3\u5b9a\u8fd9\u6b21\u5d29\u4e0d\u5d29", MOD_ID, NEXT_ID);
            return;
        }

        if (!CRASH_TYPE) {
            LOGGER.info("[allthecrash] {} \u4fee\u590d\u5b8c\u6210\uff0c\u8fd9\u6b21\u4e0d\u5d29\uff08\u4f60\u786e\u5b9a\uff1f\uff09", MOD_ID);
            return;
        }

        if (LEVEL == 0 && !hasForeignMod()) {
            LOGGER.info("[allthecrash] \u6ca1\u88c5\u5176\u4ed6\u6a21\u7ec4\uff0callthecrash \u6682\u65f6\u653e\u4f60\u4e00\u9a6c");
            return;
        }

        crash();
    }

    private static boolean hasForeignMod() {
        for (var mod : ModList.get().getMods()) {
            String id = mod.getModId();
            if ("minecraft".equals(id) || "neoforge".equals(id) || isChainMod(id)) {
                continue;
            }
            return true;
        }
        return false;
    }

    private static boolean isChainMod(String id) {
        for (String chainId : CHAIN_IDS) {
            if (chainId.equals(id)) {
                return true;
            }
        }
        return false;
    }

    private static void crash() {
        LOGGER.error("Never gonna give you up, never gonna let you down, Never gonna run around and desert you.({} is loaded)", MOD_ID);
        openBrowser();
        throw new RuntimeException("Never gonna give you up, never gonna let you down, Never gonna run around and desert you.(" + MOD_ID + " is loaded)");
    }

    private static void openBrowser() {
        // Opens the rickroll in the default browser. Desktop may be
        // unavailable on some headless JVMs, so fall back to OS helpers.
        try {
            if (java.awt.Desktop.isDesktopSupported()
                    && java.awt.Desktop.getDesktop().isSupported(java.awt.Desktop.Action.BROWSE)) {
                java.awt.Desktop.getDesktop().browse(URI.create(RICKROLL_URL));
                return;
            }
        } catch (Throwable ignored) {
            // fall through
        }
        try {
            String os = System.getProperty("os.name", "").toLowerCase(Locale.ROOT);
            if (os.contains("win")) {
                new ProcessBuilder("rundll32", "url.dll,OpenURL", RICKROLL_URL).start();
            } else if (os.contains("mac")) {
                new ProcessBuilder("open", RICKROLL_URL).start();
            } else {
                new ProcessBuilder("xdg-open", RICKROLL_URL).start();
            }
        } catch (Throwable ignored) {
            // Nothing else we can do; the crash below still happens.
        }
    }
}
