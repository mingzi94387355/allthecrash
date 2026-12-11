package com.chapple.allthecrashfixcrashfixcrashfixcrashfix;

import java.util.List;
import net.neoforged.neoforge.common.ModConfigSpec;

/**
 * Config for this level of the allthecrash chain.
 *
 * The config file is <modid>-common.toml. Every level has its own copy; only
 * the level that actually decides (the highest installed chain mod) uses its
 * crash_mod option.
 */
public final class Config {
    /** Mod ids that trigger the crash. Default: Create (create). */
    public static final ModConfigSpec.ConfigValue<List<? extends String>> CRASH_MOD;
    public static final ModConfigSpec SPEC;

    static {
        final ModConfigSpec.Builder builder = new ModConfigSpec.Builder();
        CRASH_MOD = builder
                .comment("加载这些模组就崩溃。默认检测机械动力 create。")
                .defineList("crash_mod", List.of("create"), () -> "create", String.class::isInstance);
        SPEC = builder.build();
    }

    private Config() {
    }
}
