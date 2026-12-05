package app.ezcall.android

import org.junit.Assert.*
import org.junit.Test

class SimBridgeAudioRouteTest {
    @Test fun a54PrefersRedirectAndCanFallBackToNormal() {
        val route = CallAudioRoute.initial(
            "a54", normalOnly = false, trial = null,
            model = "SM-A546E", build = "CP2A.260605.016.A546EXXUNGZJ5"
        )
        assertFalse(route.normal)
        assertTrue(route.canSwitch)
        val fallback = route.alternate()
        assertNotNull(fallback)
        assertTrue(fallback!!.normal)
        assertFalse(fallback.canSwitch)
    }

    @Test fun explicitNormalChoiceWins() {
        val route = CallAudioRoute.initial(
            "a54-normal", normalOnly = true, trial = null,
            model = "SM-A546E", build = "CP2A.260605.016.A546EXXUNGZJ5"
        )
        assertTrue(route.normal)
        assertFalse(route.canSwitch)
    }

    @Test fun explicitTrialIsNeverOverridden() {
        val redirect = CallAudioRoute.initial(
            "trial-redirect", normalOnly = true, trial = RealCallAudioTest.Mode.REDIRECT,
            model = "SM-A546E", build = "CP2A.260605.016.A546EXXUNGZJ5"
        )
        val normal = CallAudioRoute.initial(
            "trial-normal", normalOnly = false, trial = RealCallAudioTest.Mode.NORMAL,
            model = "SM-A546E", build = "CP2A.260605.016.A546EXXUNGZJ5"
        )
        assertFalse(redirect.normal)
        assertTrue(normal.normal)
        assertFalse(redirect.canSwitch)
        assertFalse(normal.canSwitch)
    }

    @Test fun knownNormalOnlyFirmwareRemainsNormal() {
        val route = CallAudioRoute.initial(
            "a05", normalOnly = false, trial = null,
            model = "SM-A055F", build = "A055FXXUJDZJ1"
        )
        assertTrue(route.normal)
        assertFalse(route.canSwitch)
    }
}