import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import axios from 'axios';
import {
  Shield, Mail, Lock, ArrowRight, Loader2,
  Phone, Key, CheckCircle2, Eye, EyeOff, X, UserCheck, Briefcase, Building
} from 'lucide-react';

// ---------------------------------------------------------------
// Tipe & Konstanta
// ---------------------------------------------------------------
type RegisterStep = 'verify_nip' | 'fill_contacts' | 'otp_verify' | 'set_password' | 'done';

interface PegawaiInfo {
  nama: string;
  jabatan: string;
  unit_kerja: string;
}

// ---------------------------------------------------------------
// Modal Pendaftaran & Aktivasi Mandiri
// ---------------------------------------------------------------
function ActivationModal({ onClose }: { onClose: () => void }) {
  const [step, setStep] = useState<RegisterStep>('verify_nip');
  const [nip, setNip] = useState('');
  const [pegawaiInfo, setPegawaiInfo] = useState<PegawaiInfo | null>(null);
  
  const [emailDinas, setEmailDinas] = useState('');
  const [noHp, setNoHp] = useState('');
  const [otp, setOtp] = useState('');
  const [activationToken, setActivationToken] = useState('');
  const [passwordBaru, setPasswordBaru] = useState('');
  const [konfirmasiPwd, setKonfirmasiPwd] = useState('');
  const [emailPersonal, setEmailPersonal] = useState('');
  const [showPwd, setShowPwd] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [info, setInfo] = useState('');

  // States untuk Non-ASN
  const [isNonAsn, setIsNonAsn] = useState(false);
  const [namaManual, setNamaManual] = useState('');
  const [jabatanManual, setJabatanManual] = useState('');
  const [entitasIdManual, setEntitasIdManual] = useState('');
  const [entitases, setEntitases] = useState<any[]>([]);

  useEffect(() => {
    axios.get('/api/auth/register/entitas')
      .then(r => setEntitases(Array.isArray(r.data) ? r.data : []))
      .catch(err => console.error(err));
  }, []);

  const inputCls = "w-full bg-slate-900/60 border border-slate-700/80 rounded-xl py-3 px-4 text-slate-200 placeholder-slate-500 focus:outline-none focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500/50 transition-all text-sm";

  // Langkah 1: Verifikasi NIP ke Database Pegawai
  const handleVerifyNip = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError('');
    try {
      const res = await axios.get(`/api/auth/register/verify-nip/${nip.trim()}?is_non_asn=${isNonAsn}`);
      if (res.data.status === 'inactive') {
        // Akun sudah didaftarkan admin tapi belum aktif
        setEmailDinas(res.data.email_dinas || '');
        setNoHp(res.data.no_hp || '');
        
        // Kirim OTP otomatis
        const otpRes = await axios.post('/api/auth/otp/send', {
          nip: nip.trim(),
          no_hp: res.data.no_hp
        });
        
        let msg = otpRes.data.message || 'OTP dikirim ke WhatsApp Anda.';
        if (otpRes.data.otp_debug) {
          msg += ` (Bypass OTP Simulasi: ${otpRes.data.otp_debug})`;
        }
        setInfo(msg);
        setStep('otp_verify');
      } else {
        if (isNonAsn) {
          setPegawaiInfo({
            nama: '',
            jabatan: '',
            unit_kerja: ''
          });
        } else {
          setPegawaiInfo(res.data);
        }
        setStep('fill_contacts');
      }
    } catch (err: any) {
      setError(err.response?.data?.detail || 'NIP/NIK tidak valid atau tidak terdaftar.');
    } finally {
      setLoading(false);
    }
  };

  // Langkah 2: Daftarkan Kontak & Kirim OTP
  const handleInitiateRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError('');
    try {
      const payload = {
        nip: nip.trim(),
        email_dinas: emailDinas.trim(),
        no_hp: noHp.trim(),
        is_non_asn: isNonAsn,
        ...(isNonAsn ? {
          nama: namaManual.trim(),
          jabatan: jabatanManual.trim(),
          entitas_id: entitasIdManual
        } : {})
      };
      const res = await axios.post('/api/auth/register/initiate', payload);
      let msg = res.data.message;
      if (res.data.otp_debug) {
        msg += ` (Bypass OTP Simulasi: ${res.data.otp_debug})`;
      }
      setInfo(msg);
      setStep('otp_verify');
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Gagal mengirim OTP.');
    } finally {
      setLoading(false);
    }
  };

  // Langkah 3: Verifikasi OTP
  const handleVerifyOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError('');
    try {
      const res = await axios.post('/api/auth/otp/verify', {
        nip: nip.trim(),
        no_hp: noHp.trim(),
        otp_code: otp.trim()
      });
      // Simpan token aktivasi dari otp/verify untuk digunakan sebagai gate saat activate.
      if (res.data?.activation_token) {
        setActivationToken(res.data.activation_token);
      }
      setStep('set_password');
    } catch (err: any) {
      setError(err.response?.data?.detail || 'OTP tidak valid atau sudah kedaluwarsa.');
    } finally {
      setLoading(false);
    }
  };

  // Langkah 4: Atur Password & Selesaikan Aktivasi
  const handleActivate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (passwordBaru !== konfirmasiPwd) {
      setError('Konfirmasi password tidak cocok.');
      return;
    }
    if (passwordBaru.length < 8) {
      setError('Password minimal 8 karakter.');
      return;
    }
    setLoading(true);
    setError('');
    try {
      await axios.post('/api/auth/activate', {
        nip: nip.trim(),
        no_hp: noHp.trim(),
        otp_code: otp.trim(),
        password_baru: passwordBaru,
        email_personal: emailPersonal.trim() || null,
        activation_token: activationToken || null,
      });
      setStep('done');
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Aktivasi gagal.');
    } finally {
      setLoading(false);
    }
  };

  // Stepper state mapper
  const getStepIndex = (s: RegisterStep) => {
    switch (s) {
      case 'verify_nip': return 0;
      case 'fill_contacts': return 1;
      case 'otp_verify': return 2;
      case 'set_password': return 3;
      default: return 0;
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/90 backdrop-blur-sm">
      <div className="bg-slate-900 border border-slate-700/60 rounded-2xl shadow-2xl w-full max-w-md overflow-hidden">
        {/* Header */}
        <div className="flex items-center justify-between p-5 border-b border-slate-800/60">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-emerald-500/20 flex items-center justify-center border border-emerald-500/30">
              <UserCheck size={18} className="text-emerald-400" />
            </div>
            <div>
              <h2 className="text-base font-bold text-slate-100">Registrasi Akun Mandiri</h2>
              <p className="text-xs text-slate-500">
                {step === 'verify_nip' && 'Verifikasi NIP Pegawai SUPD II'}
                {step === 'fill_contacts' && 'Lengkapi email dinas & nomor WhatsApp'}
                {step === 'otp_verify' && 'Verifikasi kode OTP dari WhatsApp'}
                {step === 'set_password' && 'Buat password baru untuk akun Anda'}
                {step === 'done' && 'Registrasi selesai!'}
              </p>
            </div>
          </div>
          <button onClick={onClose} className="text-slate-500 hover:text-slate-200 transition-colors">
            <X size={20} />
          </button>
        </div>

        {/* Stepper */}
        {step !== 'done' && (
          <div className="flex items-center gap-0 px-5 pt-5 pb-1">
            {['NIP', 'Kontak', 'OTP', 'Sandi'].map((label, i) => {
              const stepIdx = getStepIndex(step);
              const isActive = i === stepIdx;
              const isDone = i < stepIdx;
              return (
                <React.Fragment key={label}>
                  <div className="flex flex-col items-center gap-1">
                    <div className={`w-7 h-7 rounded-full flex items-center justify-center text-[10px] font-bold transition-all ${
                      isDone ? 'bg-emerald-500 text-white' : isActive ? 'bg-indigo-500 text-white' : 'bg-slate-800 text-slate-500'
                    }`}>
                      {isDone ? <CheckCircle2 size={14} /> : i + 1}
                    </div>
                    <span className={`text-[10px] ${isActive ? 'text-slate-200' : 'text-slate-500'}`}>{label}</span>
                  </div>
                  {i < 3 && <div className={`flex-1 h-[2px] mb-4 mx-1 ${i < stepIdx ? 'bg-emerald-500' : 'bg-slate-800'}`} />}
                </React.Fragment>
              );
            })}
          </div>
        )}

        <div className="p-6">
          {error && (
            <div className="mb-4 p-3 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-300 text-sm">
              {error}
            </div>
          )}

          {/* Langkah 1: Verifikasi NIP */}
          {step === 'verify_nip' && (
            <form onSubmit={handleVerifyNip} className="space-y-4">
              <div>
                <label className="text-xs font-medium text-slate-400 mb-1.5 block">
                  {isNonAsn ? 'NIK / Nomor Identitas (KTP)' : 'Nomor Induk Pegawai (NIP)'}
                </label>
                <input
                  required
                  className={inputCls}
                  value={nip}
                  onChange={e => setNip(e.target.value)}
                  placeholder={isNonAsn ? "Masukkan NIK 16 digit Anda..." : "Masukkan NIP 18 digit Anda..."}
                />
                
                <div className="flex items-center gap-2 mt-3">
                  <input
                    type="checkbox"
                    id="non_asn_check"
                    checked={isNonAsn}
                    onChange={e => {
                      setIsNonAsn(e.target.checked);
                      setNip('');
                      setError('');
                    }}
                    className="rounded border-slate-700 bg-slate-900 text-indigo-600 focus:ring-indigo-500 focus:ring-offset-slate-900 h-4 w-4"
                  />
                  <label htmlFor="non_asn_check" className="text-xs text-slate-300 font-medium cursor-pointer select-none">
                    Saya bukan ASN (tidak memiliki NIP)
                  </label>
                </div>

                <p className="text-[11px] text-slate-500 mt-2.5 leading-relaxed">
                  {isNonAsn 
                    ? "Sistem akan memeriksa ketersediaan identitas Anda. Data profil diisi manual setelah ini."
                    : "Sistem akan mencocokkan NIP Anda dengan database Master Pegawai Direktorat SUPD II."}
                </p>
              </div>
              <button type="submit" disabled={loading}
                className="w-full py-3 bg-indigo-600 hover:bg-indigo-500 disabled:opacity-60 text-white rounded-xl font-medium flex items-center justify-center gap-2 transition-colors">
                {loading ? <><Loader2 size={16} className="animate-spin" /> Memverifikasi...</> : <><ArrowRight size={16} /> Cek Status {isNonAsn ? 'NIK' : 'NIP'}</>}
              </button>
            </form>
          )}

          {/* Langkah 2: Lengkapi Kontak */}
          {step === 'fill_contacts' && pegawaiInfo && (
            <form onSubmit={handleInitiateRegister} className="space-y-4">
              {/* Pegawai Info Box / Input manual jika Non-ASN */}
              {isNonAsn ? (
                <div className="bg-slate-800/20 p-4 rounded-xl border border-slate-800 space-y-3">
                  <h4 className="text-xs font-semibold text-indigo-400 uppercase tracking-wider">Profil Pegawai Non-ASN</h4>
                  <div>
                    <label className="text-[11px] font-medium text-slate-400 mb-1 block">Nama Lengkap *</label>
                    <input
                      required
                      className={inputCls}
                      value={namaManual}
                      onChange={e => setNamaManual(e.target.value)}
                      placeholder="Nama Lengkap dengan Gelar"
                    />
                  </div>
                  <div>
                    <label className="text-[11px] font-medium text-slate-400 mb-1 block">Jabatan *</label>
                    <input
                      required
                      className={inputCls}
                      value={jabatanManual}
                      onChange={e => setJabatanManual(e.target.value)}
                      placeholder="e.g. Tenaga Ahli / Staf Pendukung"
                    />
                  </div>
                  <div>
                    <label className="text-[11px] font-medium text-slate-400 mb-1 block">Unit Kerja / Subdirektorat *</label>
                    <select
                      required
                      className={inputCls}
                      value={entitasIdManual}
                      onChange={e => setEntitasIdManual(e.target.value)}
                    >
                      <option value="">-- Pilih Unit Kerja --</option>
                      {entitases.map(ent => (
                        <option key={ent.id} value={ent.id}>{ent.nama} ({ent.kode})</option>
                      ))}
                    </select>
                  </div>
                </div>
              ) : (
                <div className="p-3.5 bg-slate-800/40 border border-slate-800 rounded-xl space-y-2 text-xs">
                  <div className="flex items-start gap-2.5">
                    <UserCheck size={14} className="text-emerald-400 shrink-0 mt-0.5" />
                    <div>
                      <div className="text-slate-400">Nama Pegawai:</div>
                      <div className="font-semibold text-slate-200">{pegawaiInfo.nama}</div>
                    </div>
                  </div>
                  <div className="flex items-start gap-2.5">
                    <Briefcase size={14} className="text-indigo-400 shrink-0 mt-0.5" />
                    <div>
                      <div className="text-slate-400">Jabatan:</div>
                      <div className="text-slate-300">{pegawaiInfo.jabatan}</div>
                    </div>
                  </div>
                  <div className="flex items-start gap-2.5">
                    <Building size={14} className="text-teal-400 shrink-0 mt-0.5" />
                    <div>
                      <div className="text-slate-400">Unit Kerja:</div>
                      <div className="text-slate-300">{pegawaiInfo.unit_kerja}</div>
                    </div>
                  </div>
                </div>
              )}

              <div>
                <label className="text-xs font-medium text-slate-400 mb-1 block">Email Dinas Resmi *</label>
                <input
                  required
                  type="email"
                  className={inputCls}
                  value={emailDinas}
                  onChange={e => setEmailDinas(e.target.value)}
                  placeholder="nama@kemendagri.go.id"
                />
              </div>
              <div>
                <label className="text-xs font-medium text-slate-400 mb-1 block">Nomor HP / WhatsApp *</label>
                <div className="relative">
                  <Phone size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500" />
                  <input
                    required
                    className={`${inputCls} pl-9`}
                    value={noHp}
                    onChange={e => setNoHp(e.target.value)}
                    placeholder="628xxxxxxxxx"
                  />
                </div>
                <p className="text-[11px] text-slate-500 mt-1">Kode OTP verifikasi akan dikirim ke nomor WhatsApp ini.</p>
              </div>

              <div className="flex gap-2">
                <button type="button" onClick={() => { setStep('verify_nip'); setError(''); }}
                  className="flex-1 py-2.5 border border-slate-700 text-slate-300 hover:border-slate-500 rounded-xl text-sm font-medium transition-colors">
                  Kembali
                </button>
                <button type="submit" disabled={loading}
                  className="flex-1 py-2.5 bg-indigo-600 hover:bg-indigo-500 disabled:opacity-60 text-white rounded-xl text-sm font-medium flex items-center justify-center gap-2 transition-colors">
                  {loading ? <Loader2 size={15} className="animate-spin" /> : <ArrowRight size={15} />} Kirim OTP
                </button>
              </div>
            </form>
          )}

          {/* Langkah 3: Verifikasi OTP */}
          {step === 'otp_verify' && (
            <form onSubmit={handleVerifyOtp} className="space-y-4">
              {info && <p className="text-xs text-emerald-400 bg-emerald-500/10 border border-emerald-500/20 rounded-xl p-3 leading-relaxed">{info}</p>}
              <div>
                <label className="text-xs font-medium text-slate-400 mb-1 block">Kode OTP (6 digit)</label>
                <div className="relative">
                  <Key size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500" />
                  <input
                    required
                    maxLength={6}
                    className={`${inputCls} pl-9 tracking-[0.3em] text-center text-lg font-mono`}
                    value={otp}
                    onChange={e => setOtp(e.target.value.replace(/\D/g, '').slice(0, 6))}
                    placeholder="000000"
                  />
                </div>
                <p className="text-xs text-slate-500 mt-1">Kode berlaku 10 menit</p>
              </div>
              <div className="flex gap-2">
                <button type="button" onClick={() => { setStep('fill_contacts'); setOtp(''); setError(''); }}
                  className="flex-1 py-2.5 border border-slate-700 text-slate-300 hover:border-slate-500 rounded-xl text-sm font-medium transition-colors">
                  Ubah Kontak
                </button>
                <button type="submit" disabled={loading || otp.length !== 6}
                  className="flex-1 py-2.5 bg-indigo-600 hover:bg-indigo-500 disabled:opacity-60 text-white rounded-xl text-sm font-medium flex items-center justify-center gap-2 transition-colors">
                  {loading ? <Loader2 size={15} className="animate-spin" /> : <ArrowRight size={15} />} Verifikasi
                </button>
              </div>
            </form>
          )}

          {/* Langkah 4: Set Password */}
          {step === 'set_password' && (
            <form onSubmit={handleActivate} className="space-y-4">
              <div>
                <label className="text-xs font-medium text-slate-400 mb-1 block">Buat Password Baru *</label>
                <div className="relative">
                  <Lock size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500" />
                  <input
                    required type={showPwd ? 'text' : 'password'}
                    className={`${inputCls} pl-9 pr-10`}
                    value={passwordBaru}
                    onChange={e => setPasswordBaru(e.target.value)}
                    placeholder="Minimal 8 karakter"
                  />
                  <button type="button" onClick={() => setShowPwd(s => !s)}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-500 hover:text-slate-300">
                    {showPwd ? <EyeOff size={15} /> : <Eye size={15} />}
                  </button>
                </div>
              </div>
              <div>
                <label className="text-xs font-medium text-slate-400 mb-1 block">Konfirmasi Password Baru *</label>
                <div className="relative">
                  <Lock size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500" />
                  <input
                    required type={showPwd ? 'text' : 'password'}
                    className={`${inputCls} pl-9 ${konfirmasiPwd && passwordBaru !== konfirmasiPwd ? 'border-rose-500/60' : ''}`}
                    value={konfirmasiPwd}
                    onChange={e => setKonfirmasiPwd(e.target.value)}
                    placeholder="Ulangi password"
                  />
                </div>
                {konfirmasiPwd && passwordBaru !== konfirmasiPwd && (
                  <p className="text-xs text-rose-400 mt-1">Password tidak cocok</p>
                )}
              </div>
              <div>
                <label className="text-xs font-medium text-slate-400 mb-1 block">Email Pribadi (Opsional)</label>
                <div className="relative">
                  <Mail size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500" />
                  <input type="email" className={`${inputCls} pl-9`} value={emailPersonal} onChange={e => setEmailPersonal(e.target.value)} placeholder="nama.pribadi@gmail.com" />
                </div>
              </div>
              <button type="submit" disabled={loading}
                className="w-full py-3 bg-emerald-600 hover:bg-emerald-500 disabled:opacity-60 text-white rounded-xl font-medium flex items-center justify-center gap-2 transition-colors">
                {loading ? <><Loader2 size={16} className="animate-spin" /> Mendaftarkan...</> : <><CheckCircle2 size={16} /> Selesaikan Registrasi</>}
              </button>
            </form>
          )}

          {/* Selesai */}
          {step === 'done' && (
            <div className="text-center space-y-4 py-4">
              <div className="w-16 h-16 rounded-full bg-emerald-500/20 flex items-center justify-center mx-auto border border-emerald-500/30">
                <CheckCircle2 size={36} className="text-emerald-400" />
              </div>
              <div>
                <h3 className="text-lg font-bold text-slate-100 mb-1">Registrasi Berhasil!</h3>
                <p className="text-sm text-slate-400">Akun Anda telah aktif. Silakan masuk menggunakan Email Dinas dan Password baru Anda.</p>
              </div>
              <button onClick={onClose}
                className="w-full py-3 bg-indigo-600 hover:bg-indigo-500 text-white rounded-xl font-medium flex items-center justify-center gap-2 transition-colors">
                <ArrowRight size={16} /> Kembali ke Login
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------
// Halaman Login Utama
// ---------------------------------------------------------------
export default function Login() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [showActivation, setShowActivation] = useState(false);
  const navigate = useNavigate();

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError('');
    try {
      const response = await axios.post('/api/login', { email, password });
      localStorage.setItem('dashtu_user', JSON.stringify(response.data));
      navigate('/dashboard');
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Terjadi kesalahan saat login.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-950 relative overflow-hidden">
      {showActivation && <ActivationModal onClose={() => setShowActivation(false)} />}

      {/* Background Ornaments */}
      <div className="absolute top-[-20%] right-[-10%] w-[50%] h-[50%] rounded-full bg-indigo-600/10 blur-[120px]" />
      <div className="absolute bottom-[-20%] left-[-10%] w-[50%] h-[50%] rounded-full bg-purple-600/10 blur-[120px]" />

      <div className="w-full max-w-md p-6 relative z-10">
        <div className="flex flex-col items-center mb-8">
          <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-blue-600 to-slate-900 p-[2px] mb-6 shadow-lg shadow-blue-600/20">
            <div className="w-full h-full bg-slate-900 rounded-2xl flex items-center justify-center">
              <Shield className="w-8 h-8 text-indigo-400" />
            </div>
          </div>
          <h1 className="text-3xl font-bold text-white tracking-tight">Substansi Perundang-undangan</h1>
          <p className="text-slate-400 mt-2 text-center text-sm">
            Dashboard Terpadu Tata Usaha<br/>Direktorat Sinkronisasi Urusan Pemerintahan Daerah II
          </p>
        </div>

        <div className="p-8 border border-slate-700/60 bg-white/5 rounded-2xl backdrop-blur-md">
          <form onSubmit={handleLogin} className="space-y-5">
            {error && (
              <div className="p-3 rounded-lg bg-rose-500/10 border border-rose-500/20 text-rose-400 text-sm font-medium text-center">
                {error}
              </div>
            )}

            <div className="space-y-1.5">
              <label htmlFor="email" className="text-sm font-medium text-slate-300 ml-1">Email Pegawai</label>
              <div className="relative group">
                <Mail className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-slate-500 group-focus-within:text-indigo-400 transition-colors" />
                <input
                  id="email"
                  name="email"
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="w-full bg-slate-900/50 border border-slate-700/80 rounded-xl py-3 pl-11 pr-4 text-slate-200 focus:outline-none focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500 transition-all"
                  placeholder="Masukkan email dinas resmi..."
                  required
                />
              </div>
            </div>

            <div className="space-y-1.5">
              <label htmlFor="password" className="text-sm font-medium text-slate-300 ml-1">Password</label>
              <div className="relative group">
                <Lock className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-slate-500 group-focus-within:text-indigo-400 transition-colors" />
                <input
                  id="password"
                  name="password"
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full bg-slate-900/50 border border-slate-700/80 rounded-xl py-3 pl-11 pr-4 text-slate-200 focus:outline-none focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500 transition-all"
                  placeholder="Masukkan password..."
                  required
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full bg-blue-600 hover:bg-blue-700 text-white font-medium rounded-xl py-3 px-4 flex items-center justify-center gap-2 transition-colors mt-4 disabled:opacity-70 disabled:cursor-not-allowed"
            >
              {loading ? <Loader2 className="w-5 h-5 animate-spin" /> : (
                <>Masuk Sistem <ArrowRight className="w-4 h-4" /></>
              )}
            </button>
          </form>

          {/* Tautan Pendaftaran / Aktivasi Mandiri */}
          <div className="mt-5 pt-4 border-t border-slate-800/60 text-center">
            <button
              onClick={() => setShowActivation(true)}
              className="text-xs text-slate-500 hover:text-indigo-400 transition-colors flex items-center gap-1.5 mx-auto"
            >
              <UserCheck size={13} />
              Belum punya akun? Klik di sini untuk Daftar Mandiri
            </button>
          </div>
        </div>

        <p className="text-center text-xs text-slate-500 mt-8">
          Sistem Pemerintahan Berbasis Elektronik (SPBE)<br/>© 2026 Kemendagri RI
        </p>
      </div>
    </div>
  );
}
