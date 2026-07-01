"""
Author: Dr. Christian Kehl
Date: 06-07-2025
"""
from argparse import ArgumentParser
# from glob import glob
import math
import datetime
import numpy as np

import xarray as xr
# import dask.array as da
from netCDF4 import Dataset, date2num
import h5py

# import fnmatch
import gc
import os
import re

DBG_MSG = False

# -------------------------------------------------------------------------------------------------------------------- #
def get_data_of_ndarray_nc(data_array):
    """
    :param data_array: input field
    :return: tuple of data_array np.nanmin, np.nanmax, data0, data_dx
    """
    if data_array is None or data_array.shape[0] == 0:
        return None, None, None, None
    darray = data_array.data
    dmin = np.nanmin(data_array)
    dmax = np.nanmax(data_array)
    d0 = None
    data_dx = None
    if len(data_array.shape) == 1:
        d0 = darray[0]
        if data_array.shape[0] > 1:
            data_dx = darray[1] - darray[0]
    del darray
    return dmin, dmax, d0, data_dx
# -------------------------------------------------------------------------------------------------------------------- #
def time_index_value(tx, _ft, periodic, _ft_dt=None):  # , _ft_min=None, _ft_max=None
    # expect ft to be forward-linear
    ft = _ft
    if isinstance(_ft, xr.DataArray):
        ft = ft.data
    f_dt = _ft_dt
    if f_dt is None:
        f_dt = ft[1] - ft[0]
        if type(f_dt) not in [np.float64, np.float32]:
            f_dt = datetime.timedelta(f_dt).total_seconds()
    # f_interp = (f_min + tx) / f_dt if f_dt >= 0 else (f_max + tx) / f_dt
    f_interp = tx / f_dt
    ti = int(math.floor(f_interp))
    if periodic:
        ti = ti % ft.shape[0]
    else:
        ti = max(0, min(ft.shape[0]-1, ti))
    return ti

def time_partion_value(tx, _ft, periodic, _ft_dt=None):  # , _ft_min=None, _ft_max=None
    # expect ft to be forward-linear
    ft = _ft
    if isinstance(_ft, xr.DataArray):
        ft = ft.data
    f_dt = _ft_dt
    if f_dt is None:
        f_dt = ft[1] - ft[0]
        if type(f_dt) not in [np.float64, np.float32]:
            f_dt = datetime.timedelta(f_dt).total_seconds()
    # f_interp = (f_min + tx) / f_dt if f_dt >= 0 else (f_max + tx) / f_dt
    f_interp = abs(tx / f_dt)
    if periodic:
        # print("f_interp = math.fmod({}, {})".format(f_interp, float(ft.shape[0])))
        f_interp = math.fmod(f_interp, float(ft.shape[0]))
    else:
        # print("f_interp = max({}, min({}, {}))".format(ft[0], ft[-1], f_interp))
        f_interp = max(0.0, min(float(ft.shape[0]-1), f_interp))
    f_t = f_interp - math.floor(f_interp)
    return f_t

def convert_timevalue(in_val, t0, ns_per_sec, debug=False):
    """
    :param in_val: input value
    :param t0: reference time value, in format of 'datetime.datetime' or 'np.datetime'
    :param ns_per_sec: float64 value of nanoseconds per second
    :param debug: debug-switch to print debug information
    """
    if debug:
        print("input value: {}".format(in_val))
    tval = in_val
    if isinstance(tval, datetime.datetime) or isinstance(tval, np.datetime64):
        tval = tval - t0
        if debug:
            print("converted timestep to time difference: {}".format(tval))
    if isinstance(tval, datetime.timedelta) or isinstance(tval, np.timedelta64):
        tval = np.array([tval / ns_per_sec], dtype=np.float64)[0]
        if debug:
            print("converted timedelta-value to float value: {}".format(tval))
    return tval
# -------------------------------------------------------------------------------------------------------------------- #
def perIterGC():
    gc.collect()


# Press the green button in the gutter to run the script.
if __name__ == '__main__':
    parser = ArgumentParser(description="splits a single, multi-timestep NetCDF file into multiple single-timestep NetCDFs.")
    parser.add_argument("-d", "--filedir", dest="filedir", type=str, default="None", help="head directory containing all input data and also are the store target for output files")
    parser.add_argument("-f", "--filename", dest="filename", type=str, default="None", help="netCDF filename")
    parser.add_argument("-o", "--outdir", dest="outdir", type=str, default="None", help="head output directory")
    # parser.add_argument("-F", "--Fpattern", dest="field_pattern", type=str, default='*U.nc', help="pattern of field file(s)")
    parser.add_argument("-Fv", "--Fvar", dest="field_var", type=str, default='vozocrtx', help="variable name of the target variable")
    parser.add_argument("-Fvn", "--Fvar_new", dest="new_field_var", type=str, default="None", help="output variable name of the target variable")
    parser.add_argument("--xvar", dest="xvar", type=str, default="None", help="variable name of x")
    parser.add_argument("--yvar", dest="yvar", type=str, default="None", help="variable name of y")
    parser.add_argument("--zvar", dest="zvar", type=str, default="None", help="variable name of z")
    parser.add_argument("--tvar", dest="tvar", type=str, default="None", help="variable name of t")
    args = parser.parse_args()

    filedir = args.filedir
    outdir = args.outdir
    outdir = eval(outdir) if outdir == "None" else outdir
    if outdir is None:
        outdir = filedir
    fname = args.filename

    periodicFlag = False
    is3D = True

    ns_per_sec = np.timedelta64(1, 's')  # nanoseconds in an sec
    if DBG_MSG:
        print("ns_per_sec = {}".format((ns_per_sec/np.timedelta64(1, 'ns')).astype(np.float64)))

    # Fpattern = args.field_pattern
    # if '.' in Fpattern:
    #     p_index = str.rfind(Fpattern, '.')
    #     Fpattern = Fpattern[0:p_index]

    xvar = args.xvar
    xvar = eval(xvar) if xvar=="None" else xvar
    if xvar is None:
        print("No 'xvar' given. Exiting ...")
        exit()
    yvar = args.yvar
    yvar = eval(yvar) if yvar == "None" else yvar
    if yvar is None:
        print("No 'yvar' given. Exiting ...")
        exit()
    zvar = args.zvar
    zvar = eval(zvar) if zvar == "None" else zvar
    if zvar is None:
        is3D = False
    tvar = args.tvar
    tvar = eval(tvar) if tvar == "None" else tvar
    if tvar is None:
        print("No 'tvar' given. Exiting ...")
        exit()
    Fvar = args.field_var
    Fvar = eval(Fvar) if Fvar == "None" else Fvar
    assert Fvar is not None
    Fvar_new = args.new_field_var
    Fvar_new = eval(Fvar_new) if Fvar_new == "None" else Fvar_new
    if Fvar_new is None:
        Fvar_new = Fvar

    fpath = os.path.join(filedir, fname)
    f_field = xr.open_dataset(fpath, decode_cf=False, engine='netcdf4')
    fT_nc = f_field.variables[tvar].data
    fX_nc = f_field.variables[xvar]
    fX_nc_min, fX_nc_max, fX_nc_0, fX_nc_dx = get_data_of_ndarray_nc(fX_nc)
    fX_nc = fX_nc.data
    if len(fX_nc.shape) > 1:
        fX_nc = fX_nc.flatten()
    fX_nc_shape, fX_nc_len = fX_nc.shape, fX_nc.shape[0]
    xyz_type = fX_nc.dtype
    fY_nc = f_field.variables[yvar]
    fY_nc_min, fY_nc_max, fY_nc_0, fY_nc_dy = get_data_of_ndarray_nc(fY_nc)
    fY_nc = fY_nc.data
    if len(fY_nc.shape) > 1:
        fY_nc = fY_nc.flatten()
    fY_nc_shape, fY_nc_len = fY_nc.shape, fY_nc.shape[0]
    if is3D:
        fZ_nc = f_field.variables[zvar] if zvar in f_field.variables.keys() else None
        fZ_nc_min, fZ_nc_max, fZ_nc_0, fZ_nc_dz = get_data_of_ndarray_nc(fZ_nc)
        fZ_nc = fZ_nc.data
        fZ_nc_shape, fZ_nc_len = fZ_nc.shape, fZ_nc.shape[0]
    if fZ_nc is None:
        is3D = False
    extents_nc = (np.nanmin(fX_nc), np.nanmax(fX_nc), np.nanmin(fY_nc), np.nanmax(fY_nc), np.nanmin(fZ_nc),
                  np.nanmax(fZ_nc)) if is3D else (np.nanmin(fX_nc), np.nanmax(fX_nc), np.nanmin(fY_nc), np.nanmax(fY_nc))
    f_field.close()
    del f_field
    if DBG_MSG:
        print("is3D: {}".format(is3D))
        print("fX_nc: {}".format(fX_nc))
        print("fY_nc: {}".format(fY_nc))
        if is3D:
            print("fZ_nc: {}".format(fZ_nc))
        print("fT_nc: {}".format(fT_nc))
        print("extends XYZ (NetCDF): {}".format(extents_nc))
    assert fT_nc.shape[0]
    t0 = fT_nc[0]
    ft_0 = convert_timevalue(fT_nc[0], t0, ns_per_sec, debug=False)
    ft_1 = convert_timevalue(fT_nc[1], t0, ns_per_sec, debug=False)
    fT_dt = ft_1 - ft_0
    print("fT_nc info: \n\ttype: {}\n\t|ft_NC|: {}".format(type(fT_nc), len(fT_nc)))
    # if isinstance(fT_nc[0], np.timedelta64) or isinstance(fT_nc[0], np.datetime64):
    if isinstance(fT_nc, np.ndarray):
        print("\tdtype: {}\n\torigin: {}".format(fT_nc.dtype, fT_nc[0]))
    else:
        print("\tt0: {}".format(t0))
    print("\tdt: {}".format(fT_dt))
    print("\tdt.type: {}".format(type(fT_dt)))

    polar_coords = False
    if ((fX_nc_min >= -180.1) and (fX_nc_max <= 180.1)) or ((fX_nc_min >= 0.0) and (fX_nc_max <= 360.1)) or ((fY_nc_min >= -90.1) and (fY_nc_max <= 90.1)) or ((fY_nc_min >= 0.0) and (fY_nc_max <= 180.1)):
        polar_coords = True

    seconds_per_day = 24.0*60.0*60.0
    ti_min = 0
    ti_max = fT_nc.shape[0]-1
    # idt = math.copysign(1.0 * 86400.0, fT_dt)
    idt = fT_dt
    iT = fT_nc
    tsteps = (ti_max)-ti_min  # here, we can use the full range of timestamps because our calculation always calculates step-by-step (i.e. no linear interpolation involved)
    total_items = tsteps
    t0_new = np.datetime64('2000-01-01')
    # timevalue = datetime.datetime(2000, 1, 11, 23, 59)
    time_unit_out = "seconds since 2000-01-01 00:00:00"
    f_field = xr.open_dataset(fpath, decode_cf=False, engine='netcdf4')
    for ti in range(ti_min, ti_max + 1):
        # tx0 = t0_new + float(ti) * idt
        tx0 = ti * (idt * np.timedelta64(1, 's'))
        tx0_dtime = t0_new + tx0
        tx0_dtime_string = np.datetime_as_string(tx0_dtime, unit='D')
        # tx0_dtime_string = re.sub('-_', '', tx0_dtime_string)
        tx0_dtime_string = tx0_dtime_string.replace('-', '')
        fF0 = f_field.variables[Fvar]
        fF = fF0.data[ti]
        # if fX is None:
        #     fX = f_F_0.variables[xvar]
        # if fY is None:
        #     fY = f_F_0.variables[yvar]
        # if fZ is None and is3D:
        #     fZ = f_F_0.variables[zvar].data if zvar in f_F_0.variables.keys() else None
        fX_nc
        fs_minmax = [np.finfo(np.float32).max, np.finfo(np.float32).min]
        fs_statistics = [0., 0.]
        base_fname = "field_%s" % (Fvar_new.upper(),)
        # f_filename = "%s_d%03d.nc" % (base_fname, ti, )
        f_filename = "%s_%s.nc" % (base_fname, tx0_dtime_string,)
        fs_nc_file = Dataset(os.path.join(outdir, f_filename), mode='w', format='NETCDF4_CLASSIC')
        fs_nc_xdim = fs_nc_file.createDimension('x', fX_nc_len)
        fs_nc_ydim = fs_nc_file.createDimension('y', fY_nc_len)
        fs_nc_zdim = fs_nc_file.createDimension('z', (1 if not is3D else fZ_nc_len))
        fs_nc_tdim = fs_nc_file.createDimension('time', None)
        fs_nc_xvar = fs_nc_file.createVariable(xvar, np.float32, ('x',), fill_value=np.nan)
        fs_nc_yvar = fs_nc_file.createVariable(yvar, np.float32, ('y',), fill_value=np.nan)
        fs_nc_zvar = fs_nc_file.createVariable('z' if not is3D else zvar, np.float32, ('z',), fill_value=np.nan)
        # fs_nc_tvar = fs_nc_file.createVariable(tvar, np.float64, ('time',))
        fs_nc_tvar = fs_nc_file.createVariable('time', np.float64, ('time',))
        fs_nc_file.title = "field-%s-%s" % (("3D" if is3D else "2D"), Fvar_new.upper())
        fs_nc_file.subtitle = "1d-daily"
        fs_nc_xvar.units = "arcdegree_eastwards" if polar_coords else "metres"
        fs_nc_xvar.long_name = "longitude" if polar_coords else "lateral semi-major axis"
        fs_nc_xvar.standard_name = "projection_x_coordinate"
        fs_nc_yvar.units = "arcdegree_northwards" if polar_coords else "metres"
        fs_nc_yvar.long_name = "latitude" if polar_coords else "lateral semi-minor axis"
        fs_nc_yvar.standard_name = "projection_y_coordinate"
        fs_nc_zvar.units = "metres"
        fs_nc_zvar.long_name = "vertical_depth"
        fs_nc_zvar.standard_name = "depth"
        fs_nc_tvar.units = time_unit_out
        fs_nc_tvar.long_name = "time"
        fs_nc_tvar.standard_name="time"
        fs_nc_tvar.calendar = 'gregorian'
        if fX_nc is not None:
            fs_nc_xvar[:] = fX_nc
        if fY_nc is not None:
            fs_nc_yvar[:] = fY_nc
        if fZ_nc is not None and is3D:
            fs_nc_zvar[:] = [.0, ] if not is3D else fZ_nc
        fs_nc_fval = fs_nc_file.createVariable(Fvar_new, np.float32, ('time', 'z', 'y', 'x'), fill_value=np.nan)

        # print(fF0.attrs)
        # if fF0.units is not None:
        # if 'units' in fF0.attrs:
        #     fs_nc_fval.units = fF0.units
        # if fF0.standard_name is not None:
        # if 'standard_name' in fF0.attrs:
        #     fs_nc_fval.standard_name = fF0.standard_name
        # if fF0.coordinates is not None:
        # if "coordinates" in fF0.attrs:
        #     fs_nc_fval.coordinates = fF0.coordinates
        for attr_name in fF0.attrs:
            if attr_name[0] == "_": continue
            fs_nc_fval.setncattr(attr_name, fF0.attrs[attr_name])
        # ==== === files created. === ==== #
        fval = fF[:, :, :] if is3D else fF[:, :]
        fval = np.squeeze(fval)
        fs_minmax = [min(fs_minmax[0], np.nanmin(fval)), max(fs_minmax[1], np.nanmax(fval))]
        fs_statistics[0] += fval.mean()
        fs_statistics[1] += fval.std()
        if is3D:
            fs_nc_fval[0, :, :, :] = fval
        else:
            fs_nc_fval[0, 0, :, :] = fval

        fs_nc_tvar[0] = tx0

        fs_nc_fval.valid_min = fs_minmax[0]
        fs_nc_fval.valid_max = fs_minmax[1]
        fs_nc_fval.mean = fs_statistics[0]
        fs_nc_fval.std = fs_statistics[1]

        fs_nc_file.close()
        fF = None
        fF0 = None
        if DBG_MSG:
            print("Finished timestep {} of {}.".format(ti+1, ti_max+1))
        current_item = ti
        workdone = current_item / total_items
        print("\rProgress: [{0:50s}] {1:.1f}%".format('#' * int(workdone * 50), workdone * 100), end="", flush=True)

    f_field.close()
    print("\nFinished field sampling.")

