package com.chapple.allthecrashfixcrashfixcrashfixcrash;

import com.mojang.logging.LogUtils;
import java.net.URI;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.fml.ModContainer;
import net.neoforged.fml.ModList;
import net.neoforged.fml.common.Mod;
import net.neoforged.fml.config.ModConfig;
import net.neoforged.fml.event.lifecycle.FMLLoadCompleteEvent;
import net.neoforged.fml.loading.FMLLoader;
import org.slf4j.Logger;

/**
 * allthecrashfixcrashfixcrashfixcrash - chain level 6 (crash).
 *
 * Even levels crash the client when they are the highest installed chain mod,
 * odd levels "fix" that crash. Every level defers to the next level when it is
 * installed. The crash only fires for mods listed in this level's "crash_mod"
 * config option (default: "create", the Create mod). A crash opens the browser
 * and throws, so the crash report screen appears as well.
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

    public AllTheCrash(IEventBus modEventBus, ModContainer modContainer) {
        modEventBus.addListener(this::onLoadComplete);
        modContainer.registerConfig(ModConfig.Type.COMMON, Config.SPEC);
    }

    private void onLoadComplete(final FMLLoadCompleteEvent event) {
        if (FMLLoader.getDist() != Dist.CLIENT) {
            return;
        }

        if (NEXT_ID != null && ModList.get().isLoaded(NEXT_ID)) {
            LOGGER.info("[allthecrash] {} 退避，由 {} 决定这次崩不崩", MOD_ID, NEXT_ID);
            return;
        }

        final List<String> detected = detectedMods();

        if (!CRASH_TYPE) {
            if (detected.isEmpty()) {
                LOGGER.info("[allthecrash] {} 修复完成，这次不崩（你确定？）", MOD_ID);
            } else {
                LOGGER.info("[allthecrash] {} 修复完成：已解除对 {} 的崩溃检测（这次不崩）", MOD_ID, detected);
            }
            return;
        }

        if (detected.isEmpty()) {
            LOGGER.info("[allthecrash] {} 没有检测到配置中的崩溃模组，这次放你一马", MOD_ID);
            return;
        }

        crash(detected.get(0));
    }

    /** The mods from the crash_mod config option that are actually installed. */
    private static List<String> detectedMods() {
        final List<String> loaded = new ArrayList<>();
        for (String id : Config.CRASH_MOD.get()) {
            if (ModList.get().isLoaded(id)) {
                loaded.add(id);
            }
        }
        return loaded;
    }

    private static void crash(String detected) {
        LOGGER.error("[allthecrash] {} 检测到 {}，启动崩溃流程", MOD_ID, detected);
        LOGGER.error("Never gonna give you up, never gonna let you down, Never gonna run around and desert you.({} is loaded)", detected);
        openBrowser();
        throw new RuntimeException("Never gonna give you up, never gonna let you down, Never gonna run around and desert you.(" + detected + " is loaded)");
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
