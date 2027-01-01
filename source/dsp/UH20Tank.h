// Unterholz UH-20 analog spring reverb: Accutronics Type 9 three-spring tank (9EB3C1B) driven by an OPA2134
// (150 Hz Sallen-Key high-pass + pre-emphasis shelf into the 127 mH / 58 ohm input coil), recovered by an
// OPA1655 (matching de-emphasis shelf on the 409 mH / 200 ohm output coil into 332k), and mixed back through
// a dual-gang 10k linear HALL pot into SHQ's virtual ground (RMXR = 10k, ahead of SUMME so both REC and AMP
// hear it). Exact bilinear sections verified to < 0.004 dB against ngspice (20 Hz - 20 kHz).
// SPDX-License-Identifier: AGPL-3.0-or-later
#pragma once
#include <algorithm>
#include <cmath>
#include <cstring>
#include <memory>
#include <rootstock/dsp.h>

namespace uh20 {

namespace rev {

// Accutronics 9EB3C1B three-spring parametric dispersion model (Valimaki, Parker & Abel JAES 2010;
// Gamper, Parker & Valimaki DAFx-11; Parker EURASIP JASP 2011; identical tank table to Rickhouse).
struct TankDesign {
    double rate;
    int stretch;
    double frac;
    int low[3], high[3];
    double gain[3], wide[3], level;
    double lp[5][5], hp[5];
};
inline constexpr int kTankLow = 100, kTankHigh = 200;
inline constexpr double kTankA1 = 0.62, kTankA2 = -0.6, kTankWideLoop = -0.77;
inline constexpr TankDesign kTank[3] = {
    {44100.0, 5, 0.3314446279, {2371, 2470, 2568}, {1019, 1062, 1104},
     {0.8566432556, 0.8511380382, 0.8456682001}, {0.01611674251, 0.01583942652, 0.01557924273}, 0.5258602068,
     {{0.00232118920954457, 0.00102275536889589, 0.00232118920954457, -1.63793182653043, 0.693472212604058},
      {1, -1.22675663309503, 1, -1.6320301475319, 0.814584675679082},
      {1, -1.5122347566865, 1, -1.62734002108564, 0.918777603558421},
      {1, -1.58567757048111, 1, -1.62629737441007, 0.970287250577884},
      {1, -1.60635052308597, 1, -1.62959046558319, 0.992745966207996}},
     {0.995978283024914, -1.99195656604983, 0.995978283024914, -1.991940391777, 0.991972740322657}},
    {48000.0, 6, 0.0, {2580, 2688, 2796}, {1110, 1156, 1202},
     {0.8566432556, 0.8511380382, 0.8456682001}, {0.01611707261, 0.01583975093, 0.01557956186}, 0.5253580363,
     {{0.00207082511314972, 0.000552328069467586, 0.00207082511314972, -1.66827197964128, 0.715407974380725},
      {1, -1.33269116640305, 1, -1.67291670359934, 0.827850029388255},
      {1, -1.58409972184774, 1, -1.67724643646479, 0.924588534892801},
      {1, -1.64780688579321, 1, -1.68048688126209, 0.972414465303873},
      {1, -1.66566889146051, 1, -1.68512932175517, 0.993266510947491}},
     {0.996304442969349, -1.9926088859387, 0.996304442969349, -1.9925952287503, 0.992622543127095}},
    {64000.0, 8, 0.0, {3441, 3584, 3727}, {1479, 1541, 1603},
     {0.8566432556, 0.8511380382, 0.8456682001}, {0.01611786529, 0.01584053097, 0.01558032803}, 0.5261806746,
     {{0.00152701417080346, -0.000500630361468298, 0.00152701417080346, -1.75276870932582, 0.779798695278805},
      {1, -1.60366026952083, 1, -1.7785106230779, 0.867133931318753},
      {1, -1.7603230614334, 1, -1.80075263497402, 0.941924637392586},
      {1, -1.79855371684344, 1, -1.81236398777838, 0.978781732372176},
      {1, -1.80917032477306, 1, -1.81932604701487, 0.994825413947491}},
     {0.99722704990447, -1.99445409980894, 0.99722704990447, -1.99444641054193, 0.994461789075954}},
};

// Circuit values (matched to hardware/spice/rhythm.py reverb_circuit)
inline constexpr double RDV1 = 10.0e3, RDV2 = 7.5e3;
inline constexpr double CSD = 10e-9, RSD1 = 68.1e3, RSD2 = 158e3;
inline constexpr double RSDF = 3.32e3, RSDG = 1.0e3, CSDG = 100e-9;
inline constexpr double RRDS = 47.0, LTKI = 0.127, RTKI = 58.0;
inline constexpr double LTKO = 0.409, RTKO = 200.0, RRLD = 332e3;
inline constexpr double RRG = 110.0, RRF = 8.45e3, CRF = 2.7e-9, RRL = 35.7e3, CRL = 12e-9;
inline constexpr double CRV = 4.7e-6, RREVS = 499.0, RPOT = 10.0e3, REND = 2.0, RREVP = 1.0e6, RMXR = 10.0e3, RPI2 = 10.0e3;

struct Biquad2 {
    double b0 = 1, b1 = 0, b2 = 0, a1 = 0, a2 = 0, z1 = 0, z2 = 0;
    void reset() noexcept { z1 = z2 = 0; }
    // H(s) = (n2 s^2 + n1 s + n0) / (d2 s^2 + d1 s + d0), bilinear s = K (1 - z^-1)/(1 + z^-1)
    void set(double n2, double n1, double n0, double d2, double d1, double d0, double K) noexcept {
        const double K2 = K * K;
        const double A0 = d2 * K2 + d1 * K + d0;
        const double inv = 1.0 / A0;
        b0 = (n2 * K2 + n1 * K + n0) * inv;
        b1 = 2.0 * (n0 - n2 * K2) * inv;
        b2 = (n2 * K2 - n1 * K + n0) * inv;
        a1 = 2.0 * (d0 - d2 * K2) * inv;
        a2 = (d2 * K2 - d1 * K + d0) * inv;
    }
    void set1(double n1, double n0, double d1, double d0, double K) noexcept {
        const double A0 = d1 * K + d0, inv = 1.0 / A0;
        b0 = (n1 * K + n0) * inv; b1 = (n0 - n1 * K) * inv; b2 = 0;
        a1 = (d0 - d1 * K) * inv; a2 = 0;
    }
    inline double process(double x) noexcept {
        const double y = b0 * x + z1;
        z1 = b1 * x - a1 * y + z2;
        z2 = b2 * x - a2 * y;
        return y;
    }
    bool finite() const noexcept { return std::isfinite(z1) && std::isfinite(z2); }
};

class Tank {
public:
    void prepare(double rate) noexcept {
        int b = 0;
        for (int i = 1; i < 3; ++i)
            if (std::abs(std::log(kTank[i].rate / rate)) < std::abs(std::log(kTank[b].rate / rate))) b = i;
        d_ = kTank[b];
        reset();
    }
    void reset() noexcept {
        std::memset(low_, 0, sizeof low_); std::memset(part_, 0, sizeof part_);
        std::memset(high_, 0, sizeof high_); std::memset(loopL_, 0, sizeof loopL_);
        std::memset(loopH_, 0, sizeof loopH_); std::memset(z_, 0, sizeof z_);
        pos_ = 0; tick_ = 0;
    }
    inline double process(double x) noexcept {
        double lo = 0, hi = 0; x += 1e-24;
        const int p = pos_, st = d_.stretch, t = tick_;
        alignas(16) double a[4], b[4];
        for (int s = 0; s < 3; ++s) {
            a[s] = x + d_.gain[s] * loopL_[s][(p - d_.low[s]) & kMask];
            b[s] = x + kTankWideLoop * loopH_[s][(p - d_.high[s]) & kMask];
        }
        a[3] = b[3] = 0;
        double(*w)[4] = low_[t];
        if (d_.frac != 0) {
            const double(*n)[4] = low_[t == st ? 0 : t + 1];
            for (int m = 0; m <= kTankLow; ++m) for (int s = 0; s < 4; ++s) part_[m][s] = d_.frac * (n[m][s] - part_[m][s]) + w[m][s];
            for (int m = 0; m < kTankLow; ++m) for (int s = 0; s < 4; ++s) { const double y = kTankA1 * (a[s] - part_[m + 1][s]) + part_[m][s]; w[m][s] = a[s]; a[s] = y; }
        } else {
            for (int m = 0; m < kTankLow; ++m) for (int s = 0; s < 4; ++s) { const double y = kTankA1 * (a[s] - w[m + 1][s]) + w[m][s]; w[m][s] = a[s]; a[s] = y; }
        }
        for (int s = 0; s < 4; ++s) w[kTankLow][s] = a[s];
        for (int m = 0; m < kTankHigh; ++m) for (int s = 0; s < 4; ++s) { const double y = kTankA2 * (b[s] - high_[m + 1][s]) + high_[m][s]; high_[m][s] = b[s]; b[s] = y; }
        for (int s = 0; s < 4; ++s) high_[kTankHigh][s] = b[s];
        for (int s = 0; s < 3; ++s) { loopL_[s][p] = a[s]; loopH_[s][p] = b[s]; lo += a[s]; hi += d_.wide[s] * b[s]; }
        for (int i = 0; i < 5; ++i) lo = biquad(d_.lp[i], z_[i], lo);
        pos_ = (p + 1) & kMask;
        tick_ = t + 1 == st + (d_.frac != 0) ? 0 : t + 1;
        return d_.level * biquad(d_.hp, z_[5], lo + hi);
    }
    bool finite() const noexcept { return std::isfinite(z_[0][0]) && std::isfinite(z_[5][0]); }
private:
    static constexpr int kLen = 4096, kMask = kLen - 1, kMaxStretch = 8;
    static inline double biquad(const double* c, double* z, double x) noexcept {
        const double y = c[0] * x + z[0]; z[0] = c[1] * x - c[3] * y + z[1]; z[1] = c[2] * x - c[4] * y; return y;
    }
    TankDesign d_{};
    alignas(16) double low_[kMaxStretch][kTankLow + 1][4], part_[kTankLow + 1][4], high_[kTankHigh + 1][4], loopL_[3][kLen], loopH_[3][kLen], z_[6][2];
    int pos_ = 0, tick_ = 0;
};

// Heap-allocated working buffers (Tank + decimation/upsampling resamplers, ~239 KB) wrapped in a value-copyable box
// so uh20::Engine stays small (~56 KB, matching v0.5.0) on Windows 1 MB stacks while remaining copyable for WASM
// buffered snapshots and allocating only once at construction (never on the audio thread).
struct TankState {
    static constexpr int kMaxTotalUp = 128;
    rootstock::dsp::Downsampler coilDown, fastDown;
    rootstock::dsp::Upsampler tankUp, fastUpS;
    Tank tank;
    double coilBuf[kMaxTotalUp] = {}, wetBuf[kMaxTotalUp] = {};
};
struct TankBox {
    std::unique_ptr<TankState> p = std::make_unique<TankState>();
    TankBox() = default;
    TankBox(const TankBox& o) : p(std::make_unique<TankState>(*o.p)) {}
    TankBox& operator=(const TankBox& o) { if (this != &o) *p = *o.p; return *this; }
    TankBox(TankBox&&) noexcept = default;
    TankBox& operator=(TankBox&&) noexcept = default;
    TankState* operator->() noexcept { return p.get(); }
    const TankState* operator->() const noexcept { return p.get(); }
};

// Complete analog send -> 9EB3C1B spring tank -> recovery -> dual-gang HALL pot -> SHQ virtual-ground sum
class SpringReverb {
public:
    void prepare(double innerRate) noexcept {
        fs_ = innerRate;
        const double K = 2.0 * fs_;
        // Send Sallen-Key HP with RDV1 || RDV2 source Thevenin:
        // V_rdp / V_in = (b2 s^2) / (a2 s^2 + a1 s + a0)
        // V_rdo = V_rdp * H_pre - (RSDF / (CSD * RSD1 * RSD2 * s)) * V_rdp
        const double Rth = RDV1 * RDV2 / (RDV1 + RDV2), kdiv = RDV2 / (RDV1 + RDV2);
        const double a2 = CSD * CSD * (RSD2 + Rth), a1 = CSD * (2.0 + Rth / RSD1), a0 = 1.0 / RSD1, b2 = kdiv * CSD * CSD * RSD2;
        skP_.set(b2, 0.0, 0.0, a2, a1, a0, K);
        skC_.set(0.0, b2 * RSDF / (CSD * RSD1 * RSD2), 0.0, a2, a1, a0, K);
        pre_.set1(CSDG * (RSDG + RSDF), 1.0, CSDG * RSDG, 1.0, K);
        coil_.set1(0.0, 1.0, LTKI, RRDS + RTKI, K);
        // Recovery: output coil + load, then OPA1655 non-inverting de-emphasis
        outCoil_.set1(0.0, RRLD, LTKO, RRLD + RTKO, K);
        const double t1 = RRF * CRF, t2 = RRL * CRL;
        // 1 + (RRF/(1+s t1) + RRL/(1+s t2)) / RRG
        const double rn2 = t1 * t2;
        const double rn1 = t1 + t2 + (RRF * t2 + RRL * t1) / RRG;
        const double rn0 = 1.0 + (RRF + RRL) / RRG;
        rec_.set(rn2, rn1, rn0, t1 * t2, t1 + t2, 1.0, K);
        // Decimation factor to land Tank on 44.1 / 48 / 64 kHz. Keep the 44.1/48/64 <-> 8x stage identical between
        // 8x and 32x builds (halfband::standard), placing any extra >8x factor on the outer high-rate side inside a
        // single tank-sample frame so 8x and 32x have identical tank timing and passband phase.
        totalUp_ = 1;
        while (fs_ / (2 * totalUp_) >= 40000.0 && totalUp_ < TankState::kMaxTotalUp) totalUp_ *= 2;
        wetUp_ = std::min(totalUp_, 8);
        fastUp_ = totalUp_ / wetUp_;
        st_->coilDown.prepare(wetUp_);
        st_->tankUp.prepare(wetUp_);
        if (fastUp_ > 1) {
            const auto d = rootstock::dsp::designHalfbandCascade(fs_ / fastUp_, 20000.0, 104.0);
            st_->fastDown.prepare(fastUp_, d);
            st_->fastUpS.prepare(fastUp_, d);
        }
        st_->tank.prepare(fs_ / totalUp_);
        updatePot(0.0);
        reset();
    }
    void reset() noexcept {
        skP_.reset(); skC_.reset(); pre_.reset(); coil_.reset();
        outCoil_.reset(); rec_.reset(); crvVc_ = 0.0;
        st_->coilDown.reset(); st_->tankUp.reset(); st_->fastDown.reset(); st_->fastUpS.reset(); st_->tank.reset();
        for (double& v : st_->coilBuf) v = 0;
        for (double& v : st_->wetBuf) v = 0;
        wetPos_ = 0;
        active_ = false;
    }
    void updatePot(double hall) noexcept {
        const double x = std::clamp(hall / 10.0, 0.0, 1.0);
        if (x == potX_ && potBuilt_) return;
        potX_ = x; potBuilt_ = true;
        const double r2 = REND + x * RPOT, r1a = REND + (1.0 - x) * RPOT, r1b = REND + x * RPOT;
        const double rloadW = 1.0 / (1.0 / r1b + 1.0 / RREVP + 1.0 / RMXR);
        const double kW = rloadW / (r1a + rloadW);
        const double rInRvt = 1.0 / (1.0 / r2 + 1.0 / (r1a + rloadW));
        const double kRvt = rInRvt / (RREVS + rInRvt);
        // Exact dual-pot transfer into SHQ; subtract the -120.6 dB end-resistance floor at x=0 so HALL=0 is exact 0
        constexpr double k0 = [] {
            const double r20 = REND, r1a0 = REND + RPOT, r1b0 = REND;
            const double rw = 1.0 / (1.0 / r1b0 + 1.0 / RREVP + 1.0 / RMXR);
            const double ri = 1.0 / (1.0 / r20 + 1.0 / (r1a0 + rw));
            return (RPI2 / RMXR) * (ri / (RREVS + ri)) * (rw / (r1a0 + rw));
        }();
        potGain_ = std::max(0.0, (RPI2 / RMXR) * kRvt * kW - k0);
        const double tau = CRV * (RREVS + rInRvt);
        crvAlpha_ = -std::expm1(-1.0 / (tau * fs_));
    }
    void sleep() noexcept { if (active_) reset(); }
    // One inner sample: dry = AC signal at b3s (same polarity as output); returns wet contribution to sum into SHQ.
    inline double tick(double dry) noexcept {
        active_ = true;
        auto& st = *st_.p;
        const double rdo = softRail(pre_.process(skP_.process(dry)) - skC_.process(dry), -14.5, 14.5, 0.5);
        st.coilBuf[wetPos_] = coil_.process(rdo);
        const double tke = st.wetBuf[wetPos_];
        if (++wetPos_ == totalUp_) {
            wetPos_ = 0;
            if (fastUp_ == 1) {
                st.tankUp.process(st.tank.process(st.coilDown.process(st.coilBuf)), st.wetBuf);
            } else {
                double mid[8];
                for (int k = 0; k < wetUp_; ++k) mid[k] = st.fastDown.process(st.coilBuf + k * fastUp_);
                st.tankUp.process(st.tank.process(st.coilDown.process(mid)), mid);
                for (int k = 0; k < wetUp_; ++k) st.fastUpS.process(mid[k], st.wetBuf + k * fastUp_);
            }
        }
        const double rro = softRail(rec_.process(outCoil_.process(tke)), -14.5, 14.5, 0.5);
        crvVc_ += (rro - crvVc_) * crvAlpha_;
        return potGain_ * (rro - crvVc_);
    }
    bool finite() const noexcept {
        return skP_.finite() && skC_.finite() && pre_.finite() && coil_.finite()
            && outCoil_.finite() && rec_.finite() && std::isfinite(crvVc_) && st_->tank.finite();
    }
    double potGain() const noexcept { return potGain_; }
private:
    static inline double softRail(double x, double lo, double hi, double k) noexcept {
        if (x > hi - k) return hi - k * std::exp(-(x - (hi - k)) / k);
        if (x < lo + k) return lo + k * std::exp((x - (lo + k)) / k);
        return x;
    }
    double fs_ = 384000.0, potX_ = -1.0, potGain_ = 0.0, crvVc_ = 0.0, crvAlpha_ = 0.0;
    bool potBuilt_ = false, active_ = false;
    int totalUp_ = 8, wetUp_ = 8, fastUp_ = 1, wetPos_ = 0;
    Biquad2 skP_, skC_, pre_, coil_, outCoil_, rec_;
    TankBox st_;
};

}  // namespace rev
}  // namespace uh20
